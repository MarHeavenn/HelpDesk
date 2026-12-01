"""Caso de uso de fijacion de prioridad de un ticket (RF-22, RF-26).

El ticket ya viene resuelto y autorizado por `get_modifiable_ticket`
(T4), de modo que aqui solo se valida el catalogo, se decide si hay
cambio efectivo y, en tal caso, se muta el ticket y se registra la
modificacion. La validacion y el registro viven en la logica de negocio,
nunca en la interfaz.

Reglas:
- Valor fuera del catalogo o no textual -> `TicketValidationError`
  (RF-21, RF-29.1, RF-29.3), sin modificar ni registrar.
- Valor igual a la prioridad vigente -> sin cambio y sin registro
  (RF-22).
- Cambio efectivo -> muta `Ticket.priority` y anade un registro con el
  responsable de la sesion, la fecha/hora del sistema y los valores
  anterior (`None` en la primera prioridad) y nuevo (RF-26).
- Si el ticket esta `Resuelto`/`Cerrado`, el cambio de prioridad re-congela
  el SLA con el tiempo objetivo **vigente en ese momento** para la nueva
  prioridad, manteniendo la fecha de resolucion ya registrada (HU-14,
  RF-76).
"""

from datetime import datetime, timezone

from app.modules.sla.domain.entities import TicketSlaSnapshot
from app.modules.sla.interface.contract import get_ticket_sla
from app.modules.tickets.application.create_ticket import TicketValidationError
from app.modules.tickets.domain.entities import (
    PRIORITY_FIELD,
    RESOLVED_STATUSES,
    Ticket,
    TicketModification,
    validate_priority,
)
from app.modules.tickets.infrastructure.ticket_modification_log import (
    InMemoryTicketModificationLog,
)


def _re_freeze_resolved(ticket: Ticket, new_priority: str) -> None:
    """Re-congela el objetivo del resuelto con la configuracion vigente.

    El snapshot se construye sin `resolved_target_minutes` para que el
    calculo resuelva la configuracion actual de la nueva prioridad; luego
    el ticket queda congelado con ese nuevo objetivo (HU-14, RF-76).
    """
    if ticket.status not in RESOLVED_STATUSES or ticket.resolved_at is None:
        return
    sla = get_ticket_sla(
        TicketSlaSnapshot(
            priority=new_priority,
            created_at=ticket.created_at,
            resolved_at=ticket.resolved_at,
        ),
        now=ticket.resolved_at,
    )
    ticket.resolved_target_minutes = (
        sla.target_minutes if sla is not None else None
    )


def set_ticket_priority(
    ticket: Ticket,
    priority: object,
    actor_id: str,
    modifications: InMemoryTicketModificationLog,
    now: datetime | None = None,
) -> Ticket:
    """Fija la prioridad del ticket resuelto y devuelve el ticket.

    Lanza `TicketValidationError` si `priority` no es texto o no
    pertenece a `PRIORITIES` (RF-21, RF-29.1, RF-29.3), sin tocar el
    ticket ni el registro. Si coincide con la prioridad vigente no hay
    cambio ni registro (RF-22). En un cambio efectivo muta el ticket y
    anade `TicketModification` con `previous_value` vacio en la primera
    asignacion, `actor_id` de la sesion y `changed_at` del sistema
    (RF-26). El registro no forma parte del ticket devuelto.
    """
    try:
        new_priority = validate_priority(priority)
    except ValueError as exc:
        if isinstance(exc, TicketValidationError):
            raise
        raise TicketValidationError(str(exc)) from exc

    if ticket.priority == new_priority:
        return ticket

    previous_priority = ticket.priority
    ticket.priority = new_priority
    _re_freeze_resolved(ticket, new_priority)
    modifications.add(
        TicketModification(
            ticket_id=ticket.id,
            field=PRIORITY_FIELD,
            previous_value=previous_priority,
            new_value=new_priority,
            actor_id=actor_id,
            changed_at=now if now is not None else datetime.now(timezone.utc),
        )
    )
    return ticket


def set_persistent_ticket_priority(
    *, ticket_id: str, priority: object, actor_id: str,
    actor_role: str, actor_company_id: str | None, now: datetime | None = None,
) -> Ticket:
    """Revalida bajo bloqueo y confirma prioridad e historial en una transacción."""
    from app.modules.tickets.application.get_modifiable_ticket import get_modifiable_ticket
    from app.modules.tickets.infrastructure.ticket_repository import InMemoryTicketRepository
    from app.modules.tickets.infrastructure.ticket_transaction import ticket_transaction

    class LockedRepository:
        def __init__(self, ticket):
            self.ticket = ticket

        def find_by_id(self, _ticket_id):
            return self.ticket

    class BoundModifications:
        def __init__(self, conn):
            self.conn = conn

        def add(self, modification):
            InMemoryTicketModificationLog().add(modification, self.conn)

    with ticket_transaction(ticket_id) as (locked, conn):
        ticket = get_modifiable_ticket(
            ticket_id=ticket_id, actor_role=actor_role,
            actor_company_id=actor_company_id, actor_id=actor_id,
            tickets=LockedRepository(locked),
        )
        previous = ticket.priority
        updated = set_ticket_priority(ticket, priority, actor_id, BoundModifications(conn), now)
        if updated.priority != previous:
            InMemoryTicketRepository().save_priority(updated, conn)
    return updated
