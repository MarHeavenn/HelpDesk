"""Caso de uso de actualizacion de estado de un ticket (HU-03 y HU-08).

El ticket ya viene resuelto y autorizado por `get_modifiable_ticket`
(HU-03), que ademas rechaza los tickets `Cerrado` (RF-28/RF-75). Aqui se
valida el catalogo, se comprueba el flujo del ciclo de vida de HU-08, se
decide si hay cambio efectivo y, en tal caso, se muta el ticket y se
registra la modificacion.

Reglas:
- Valor fuera del catalogo o no textual -> `TicketValidationError`
  (RF-21, RF-29.1, RF-29.3), sin modificar ni registrar.
- Valor igual al estado vigente -> sin cambio y sin registro (HU-03,
  RF-74). En un ticket cerrado no se llega aqui: `get_modifiable_ticket`
  responde 409 antes (RF-75).
- Transicion fuera del flujo de `STATUS_TRANSITIONS` -> 
  `InvalidStatusTransitionError` (HU-08, RF-73), sin modificar ni
  registrar. Solo se evalua con un destino valido del catalogo.
- Cambio efectivo -> muta `Ticket.status` y anade un registro con el
  responsable de la sesion, la fecha/hora del sistema y los valores
  anterior y nuevo (RF-26, RF-72).
- Resolucion (HU-05, RF-46): al pasar a `Resuelto` o `Cerrado` se fija
  `resolved_at` con el mismo instante del registro; al volver a un estado
  no resuelto se descarta. `Resuelto` -> `Cerrado` conserva el instante
  original. Un cambio al mismo estado no toca `resolved_at`.
- Objetivo congelado (HU-14, RF-76): al resolver se guarda una sola vez el
  tiempo objetivo vigente en ese momento (`resolved_target_minutes`); al
  reabrir se descarta junto con `resolved_at`, de modo que el SLA vuelve a
  derivarse de la configuracion vigente.
"""

from collections.abc import Callable
from datetime import datetime, timezone

from app.modules.sla.domain.entities import TicketSlaSnapshot
from app.modules.sla.interface.contract import get_ticket_sla
from app.modules.tickets.application.create_ticket import TicketValidationError
from app.modules.tickets.domain.entities import (
    CLOSED_STATUS,
    NOTIFICATION_TYPE_REOPENED,
    NOTIFICATION_TYPE_RESOLVED,
    NOTIFICATION_TYPE_STATUS_CHANGED,
    OPEN_STATUS,
    RESOLVED_STATUS,
    RESOLVED_STATUSES,
    STATUS_FIELD,
    Ticket,
    TicketModification,
    is_allowed_status_transition,
    validate_status,
)
from app.modules.tickets.infrastructure.ticket_modification_log import (
    InMemoryTicketModificationLog,
)

# Mensaje unico del 409 de transicion no permitida (HU-08, RF-73): se
# distingue del 409 `ticket is closed` de HU-03.
INVALID_STATUS_TRANSITION_MESSAGE = "invalid status transition"


class InvalidStatusTransitionError(ValueError):
    """La transicion solicitada no pertenece al flujo del ciclo de vida."""


def _resolved_target_minutes(
    ticket: Ticket, resolved_at: datetime
) -> int | None:
    """Objetivo de SLA vigente al resolver, o `None` sin prioridad."""
    sla = get_ticket_sla(
        TicketSlaSnapshot(
            priority=ticket.priority,
            created_at=ticket.created_at,
            resolved_at=resolved_at,
        ),
        now=resolved_at,
    )
    return sla.target_minutes if sla is not None else None


def update_ticket_status(
    ticket: Ticket,
    status: object,
    actor_id: str,
    modifications: InMemoryTicketModificationLog,
    now: datetime | None = None,
    notify: Callable[..., object] | None = None,
) -> Ticket:
    """Actualiza el estado del ticket resuelto y devuelve el ticket.

    Lanza `TicketValidationError` si `status` no es texto o no pertenece
    a `STATUSES` (RF-21, RF-29.1, RF-29.3), sin tocar el ticket ni el
    registro. Si coincide con el estado vigente no hay cambio ni registro
    (RF-74). Lanza `InvalidStatusTransitionError` si el destino es valido
    pero no figura en el flujo de RF-71, sin tocar nada (RF-73). En un
    cambio efectivo muta el ticket y anade `TicketModification` con los
    valores anterior y nuevo, `actor_id` de la sesion y `changed_at` del
    sistema (RF-26, RF-72). El registro no forma parte del ticket devuelto.
    """
    try:
        new_status = validate_status(status)
    except ValueError as exc:
        if isinstance(exc, TicketValidationError):
            raise
        raise TicketValidationError(str(exc)) from exc

    if ticket.status == new_status:
        return ticket

    if not is_allowed_status_transition(ticket.status, new_status):
        raise InvalidStatusTransitionError(INVALID_STATUS_TRANSITION_MESSAGE)

    changed_at = now if now is not None else datetime.now(timezone.utc)
    previous_status = ticket.status
    ticket.status = new_status
    if new_status in RESOLVED_STATUSES:
        # `Resuelto` -> `Cerrado` conserva la resolucion original; el
        # primer paso a un estado resuelto fija el instante y congela el
        # objetivo vigente en ese momento (RF-46, HU-14 RF-76).
        if previous_status not in RESOLVED_STATUSES and ticket.resolved_at is None:
            ticket.resolved_at = changed_at
            ticket.resolved_target_minutes = _resolved_target_minutes(
                ticket, changed_at
            )
    else:
        # Reapertura antes del cierre: el SLA vuelve a evolucionar desde
        # la creacion.
        # Reapertura: el SLA vuelve a evolucionar desde la creacion y con
        # la configuracion vigente (HU-14, RF-76).
        ticket.resolved_at = None
        ticket.resolved_target_minutes = None
    modifications.add(
        TicketModification(
            ticket_id=ticket.id,
            field=STATUS_FIELD,
            previous_value=previous_status,
            new_value=new_status,
            actor_id=actor_id,
            changed_at=changed_at,
        )
    )
    if notify is not None:
        if new_status == RESOLVED_STATUS:
            event_type = NOTIFICATION_TYPE_RESOLVED
        elif previous_status == CLOSED_STATUS and new_status == OPEN_STATUS:
            event_type = NOTIFICATION_TYPE_REOPENED
        else:
            event_type = NOTIFICATION_TYPE_STATUS_CHANGED
        notify(
            event_type=event_type,
            ticket=ticket,
            actor_id=actor_id,
            previous_value=previous_status,
            new_value=new_status,
        )
    return ticket


def set_persistent_ticket_status(
    *, ticket_id: str, status: object, actor_id: str, actor_role: str,
    actor_company_id: str | None, now: datetime | None = None,
    notify: Callable[..., object] | None = None,
    persist_notifications: Callable[..., object] | None = None,
) -> Ticket:
    """Cambia el estado e historial atómicamente y notifica tras el commit."""
    from app.modules.tickets.application.get_modifiable_ticket import get_modifiable_ticket
    from app.modules.tickets.application.persistent_ticket_support import (
        LockedTicketRepository, TransactionModificationLog,
    )
    from app.modules.tickets.infrastructure.ticket_repository import InMemoryTicketRepository
    from app.modules.tickets.infrastructure.ticket_transaction import ticket_transaction

    events = []
    with ticket_transaction(ticket_id) as (locked, conn):
        ticket = get_modifiable_ticket(
            ticket_id=ticket_id, actor_role=actor_role, actor_id=actor_id,
            actor_company_id=actor_company_id, tickets=LockedTicketRepository(locked),
        )
        previous = ticket.status
        updated = update_ticket_status(
            ticket, status, actor_id, TransactionModificationLog(conn), now,
            notify=lambda **event: events.append(event),
        )
        if updated.status != previous:
            InMemoryTicketRepository().save_status(updated, conn)
        if persist_notifications is not None:
            for event in events:
                persist_notifications(conn, **event)
    if notify is not None:
        for event in events:
            notify(**event)
    return updated
