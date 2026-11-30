"""Siembra tickets demo identificados sin reemplazar tickets existentes."""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

from app.infrastructure.db import connection, postgres_configured
from app.modules.identity.infrastructure.user_repository import InMemoryUserRepository
from app.modules.sla.application.policies import target_minutes_for
from app.modules.tickets.domain.entities import AssignmentRecord, Ticket
from app.modules.tickets.infrastructure.assignment_log import InMemoryAssignmentLog
from app.modules.tickets.infrastructure.ticket_repository import InMemoryTicketRepository
from dev_server import SLA_DEMO_TICKETS
from scripts.seed_demo_identity import DemoSeedConflict


SEED_KEYS = ("email-sync-v1", "invoice-v1", "report-access-v1", "printer-v1")


def seed_demo_tickets(company_id, requester_id, administrator_id, technician_id,
                      technician_name, *, now=None):
    """Crea el lote faltante en una transacción; no infiere tickets previos."""
    if not postgres_configured():
        raise RuntimeError("La semilla demo requiere PostgreSQL")
    users = InMemoryUserRepository()
    for account_id, role in (
        (requester_id, "cliente"), (administrator_id, "administrador"),
        (technician_id, "tecnico"),
    ):
        user = users.find_by_id(account_id)
        if (user is None or user.company_id != company_id or user.role != role
                or user.status != "active"):
            raise DemoSeedConflict("cuenta demo no disponible o incompatible")
    reference = now if now is not None else datetime.now(timezone.utc)
    tickets = InMemoryTicketRepository()
    assignments = InMemoryAssignmentLog()
    created = []
    with connection() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
                     ("helpdesk:demo:tickets:v1",))
        for key, spec in zip(SEED_KEYS, SLA_DEMO_TICKETS):
            existing = conn.execute(
                "SELECT ticket_id::text AS ticket_id FROM demo_ticket_seeds WHERE seed_key=%s",
                (key,),
            ).fetchone()
            if existing is not None:
                ticket = tickets.find_by_id_for_update(existing["ticket_id"], conn)
                if ticket is None or ticket.company_id != company_id or ticket.requester_id != requester_id:
                    raise DemoSeedConflict("ticket demo pertenece a otra empresa o solicitante")
                continue
            created_at = reference - timedelta(minutes=spec["age_minutes"])
            minutes_ago = spec["resolved_minutes_ago"]
            resolved_at = reference - timedelta(minutes=minutes_ago) if minutes_ago is not None else None
            assigned = bool(spec["assigned"])
            ticket = Ticket(
                id=str(uuid4()), title=spec["title"], description=spec["description"],
                requester_id=requester_id, created_at=created_at, priority=spec["priority"],
                status=spec["status"], company_id=company_id,
                assignee_id=technician_id if assigned else None,
                assignee_name=technician_name if assigned else None,
                resolved_at=resolved_at,
                resolved_target_minutes=target_minutes_for(spec["priority"]) if resolved_at else None,
            )
            tickets.add(ticket, conn)
            if assigned:
                assignments.add(AssignmentRecord(
                    ticket.id, None, technician_id, administrator_id,
                    created_at + timedelta(minutes=1),
                ), conn)
            conn.execute("INSERT INTO demo_ticket_seeds(seed_key,ticket_id) VALUES (%s,%s)",
                         (key, ticket.id))
            created.append(ticket)
    return created
