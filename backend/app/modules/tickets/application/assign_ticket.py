"""Caso de uso de asignacion y reasignacion de un ticket (RF-32, RF-33, RF-37).

El ticket ya viene resuelto y autorizado por `get_assignable_ticket`
(T5), que ademas rechaza los tickets `Cerrado` con 409 (RF-39.4). Aqui
solo se valida el tecnico solicitado, se decide si hay cambio efectivo y,
en tal caso, se muta el ticket y se registra la asignacion.

Reglas:
- El identificador del tecnico debe tener formato UUID y corresponder a
  un usuario existente con rol `tecnico`, resuelto por el colaborador
  inyectado (`resolve_technician`), nunca por las estructuras internas de
  `identity` (D10, RF-39.3). Cualquier fallo produce el mismo
  `TicketValidationError` (`assignee is not a valid technician`): no se
  distingue entre no UUID, inexistente, cliente o administrador, ni se
  revela si el usuario existe (RF-39.3).
- Repetir el tecnico vigente en un ticket no cerrado no cambia nada ni
  registra (RF-33, RF-37); solo los cambios efectivos se registran.
- Cambio efectivo: fija `assignee_id` y `assignee_name` con la vista
  resuelta (proyeccion del nombre, D8) y anade un `AssignmentRecord` con
  el tecnico anterior (`None` en la primera), el nuevo, el `actor_id` de
  la sesion y la fecha/hora del sistema (RF-37). El registro no forma
  parte del ticket devuelto.
- No modifica prioridad, estado, fecha de creacion ni solicitante
  (RF-32, RF-33).
"""

from collections.abc import Callable
from datetime import datetime, timezone
from typing import Protocol

from app.modules.tickets.application.create_ticket import TicketValidationError
from app.modules.tickets.domain.entities import (
    NOTIFICATION_TYPE_ASSIGNED,
    NOTIFICATION_TYPE_REASSIGNED,
    AssignmentRecord,
    Ticket,
    is_valid_uuid_format,
)
from app.modules.tickets.infrastructure.assignment_log import (
    InMemoryAssignmentLog,
)

# Mensaje unico del 422 de tecnico invalido (contrato del plan, seccion 2):
# no distingue entre no UUID, inexistente, cliente o administrador.
INVALID_TECHNICIAN_MESSAGE = "assignee is not a valid technician"


class _TechnicianView(Protocol):
    """Vista minima del tecnico resuelto por el contrato de `identity`."""

    id: str
    name: str


def assign_ticket(
    ticket: Ticket,
    technician_id: object,
    actor_id: str,
    resolve_technician: Callable[[object], _TechnicianView | None],
    assignments: InMemoryAssignmentLog,
    now: datetime | None = None,
    notify: Callable[..., object] | None = None,
) -> Ticket:
    """Asigna o reasigna el tecnico del ticket resuelto y lo devuelve.

    Lanza `TicketValidationError` con `INVALID_TECHNICIAN_MESSAGE` si el
    identificador no tiene formato UUID o el contrato de `identity` no lo
    resuelve como tecnico existente (RF-39.3), sin tocar el ticket ni el
    registro. Si coincide con el tecnico vigente no hay cambio ni registro
    (RF-33). En un cambio efectivo muta `assignee_id`/`assignee_name` y
    anade `AssignmentRecord` con el anterior, el nuevo, `actor_id` de la
    sesion y `assigned_at` del sistema (RF-32, RF-33, RF-37). El registro
    no forma parte del ticket devuelto.
    """
    if not is_valid_uuid_format(technician_id):
        raise TicketValidationError(INVALID_TECHNICIAN_MESSAGE)

    technician = resolve_technician(technician_id)
    if technician is None:
        raise TicketValidationError(INVALID_TECHNICIAN_MESSAGE)
    if not getattr(technician, "eligible", True):
        raise TicketValidationError(INVALID_TECHNICIAN_MESSAGE)

    if ticket.assignee_id == technician.id:
        return ticket

    previous_assignee_id = ticket.assignee_id
    previous_assignee_name = ticket.assignee_name
    ticket.assignee_id = technician.id
    ticket.assignee_name = technician.name
    assignments.add(
        AssignmentRecord(
            ticket_id=ticket.id,
            previous_assignee_id=previous_assignee_id,
            new_assignee_id=technician.id,
            actor_id=actor_id,
            assigned_at=now if now is not None else datetime.now(timezone.utc),
        )
    )
    if notify is not None:
        notify(
            event_type=(
                NOTIFICATION_TYPE_ASSIGNED
                if previous_assignee_id is None
                else NOTIFICATION_TYPE_REASSIGNED
            ),
            ticket=ticket,
            actor_id=actor_id,
            previous_value=previous_assignee_name,
            new_value=technician.name,
        )
    return ticket


def assign_persistent_ticket(
    *, ticket_id: str, technician_id: object, actor_id: str, actor_role: str,
    actor_company_id: str | None, resolve_technician, now: datetime | None = None,
    notify: Callable[..., object] | None = None,
    persist_notifications: Callable[..., object] | None = None,
) -> Ticket:
    """Revalida bajo bloqueo y confirma ticket e historial conjuntamente."""
    from app.modules.tickets.application.get_assignable_ticket import get_assignable_ticket
    from app.modules.tickets.application.persistent_ticket_support import LockedTicketRepository
    from app.modules.tickets.infrastructure.ticket_repository import InMemoryTicketRepository
    from app.modules.tickets.infrastructure.ticket_transaction import ticket_transaction

    events = []
    with ticket_transaction(ticket_id) as (locked, conn):
        ticket = get_assignable_ticket(
            ticket_id, actor_role, LockedTicketRepository(locked), actor_company_id,
        )

        class TransactionAssignmentLog:
            def add(self, record):
                InMemoryAssignmentLog().add(record, conn)

        previous = ticket.assignee_id
        updated = assign_ticket(
            ticket, technician_id, actor_id, resolve_technician,
            TransactionAssignmentLog(), now, lambda **event: events.append(event),
        )
        if updated.assignee_id != previous:
            InMemoryTicketRepository().save_assignment(updated, conn)
        if persist_notifications is not None:
            for event in events:
                persist_notifications(conn, **event)
    if notify is not None:
        for event in events:
            notify(**event)
    return updated
