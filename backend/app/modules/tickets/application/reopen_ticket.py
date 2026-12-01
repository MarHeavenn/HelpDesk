"""Caso de uso de reapertura de un ticket cerrado (HU-08, RF-76, RF-80).

El ticket ya viene resuelto y autorizado por `get_reopenable_ticket`
(solo administrador y solo en estado `Cerrado`). Aqui solo se muta el
estado a `Abierto`, se descartan `resolved_at` y el objetivo de SLA
congelado para que el SLA vuelva a evolucionar desde la creacion con la
configuracion vigente, y se registra la modificacion.

No toca prioridad, tecnico responsable, solicitante, titulo, descripcion
ni fecha de creacion. El registro reutiliza `TicketModification`, de modo
que el historial de HU-09 lo vera sin un formato nuevo.
"""

from collections.abc import Callable
from datetime import datetime, timezone

from app.modules.tickets.domain.entities import (
    CLOSED_STATUS,
    NOTIFICATION_TYPE_REOPENED,
    OPEN_STATUS,
    STATUS_FIELD,
    Ticket,
    TicketModification,
)
from app.modules.tickets.infrastructure.ticket_modification_log import (
    InMemoryTicketModificationLog,
)


def reopen_ticket(
    ticket: Ticket,
    actor_id: str,
    modifications: InMemoryTicketModificationLog,
    now: datetime | None = None,
    notify: Callable[..., object] | None = None,
) -> Ticket:
    """Reabre el ticket cerrado y devuelve el ticket en `Abierto`.

    Muta `Ticket.status`, descarta `resolved_at` y el objetivo de SLA
    congelado (RF-80, HU-14 RF-76) y anade el registro `Cerrado` ->
    `Abierto` con el responsable de la sesion y la fecha y hora del sistema
    (RF-76). El registro no forma parte del ticket devuelto.
    """
    changed_at = now if now is not None else datetime.now(timezone.utc)
    previous_status = ticket.status
    ticket.status = OPEN_STATUS
    ticket.resolved_at = None
    # HU-14, RF-76: al reabrir se descarta el objetivo congelado para que el
    # SLA vuelva a derivarse de la configuracion vigente.
    ticket.resolved_target_minutes = None
    modifications.add(
        TicketModification(
            ticket_id=ticket.id,
            field=STATUS_FIELD,
            previous_value=previous_status,
            new_value=OPEN_STATUS,
            actor_id=actor_id,
            changed_at=changed_at,
        )
    )
    if notify is not None:
        notify(
            event_type=NOTIFICATION_TYPE_REOPENED,
            ticket=ticket,
            actor_id=actor_id,
            previous_value=previous_status,
            new_value=OPEN_STATUS,
        )
    return ticket


def reopen_persistent_ticket(
    *, ticket_id: str, actor_id: str, actor_role: str,
    actor_company_id: str | None, now: datetime | None = None,
    notify: Callable[..., object] | None = None,
    persist_notifications: Callable[..., object] | None = None,
) -> Ticket:
    """Reabre e inscribe el cambio de forma atómica; notifica tras confirmar."""
    from app.modules.tickets.application.get_reopenable_ticket import get_reopenable_ticket
    from app.modules.tickets.application.persistent_ticket_support import (
        LockedTicketRepository, TransactionModificationLog,
    )
    from app.modules.tickets.infrastructure.ticket_repository import InMemoryTicketRepository
    from app.modules.tickets.infrastructure.ticket_transaction import ticket_transaction

    events = []
    with ticket_transaction(ticket_id) as (locked, conn):
        ticket = get_reopenable_ticket(
            ticket_id=ticket_id, actor_role=actor_role,
            actor_company_id=actor_company_id, tickets=LockedTicketRepository(locked),
        )
        updated = reopen_ticket(
            ticket, actor_id, TransactionModificationLog(conn), now,
            notify=lambda **event: events.append(event),
        )
        InMemoryTicketRepository().save_status(updated, conn)
        if persist_notifications is not None:
            for event in events:
                persist_notifications(conn, **event)
    if notify is not None:
        for event in events:
            notify(**event)
    return updated
