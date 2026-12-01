"""D.2: tickets demo identificados y preservados en PostgreSQL aislado."""

from datetime import datetime, timezone
import os
import subprocess
import sys
from uuid import uuid4

import psycopg
import pytest

from test_hu26_ticket_modification_sql import sandbox  # noqa: F401
from test_hu26_demo_identity_sql import _environment
from scripts.seed_demo_identity import seed_demo_identity
from app.modules.identity.infrastructure.user_repository import InMemoryUserRepository
from app.modules.tickets.infrastructure.ticket_repository import InMemoryTicketRepository
from app.modules.tickets.domain.entities import Ticket
from dev_server import SLA_DEMO_TICKETS


def _users():
    repo = InMemoryUserRepository()
    return (
        repo.find_by_email("cliente@helpdesk.dev"),
        repo.find_by_email("admin.empresa@helpdesk.dev"),
        repo.find_by_email("tecnico@helpdesk.dev"),
    )


def test_demo_tickets_are_scoped_idempotent_and_keep_progress(sandbox):
    from scripts.seed_demo_tickets import seed_demo_tickets

    company = seed_demo_identity(_environment()).company_id
    client, admin, technician = _users()
    ordinary = Ticket(
        str(uuid4()), SLA_DEMO_TICKETS[0]["title"], "Ticket normal",
        client.id, datetime.now(timezone.utc), company_id=company,
    )
    InMemoryTicketRepository().add(ordinary)
    created = seed_demo_tickets(company, client.id, admin.id, technician.id, technician.name)
    assert len(created) == len(SLA_DEMO_TICKETS)
    assert all(ticket.company_id == company for ticket in created)
    with sandbox.connect() as conn:
        conn.execute("UPDATE tickets SET status='Cerrado',title='Progreso' WHERE id=%s",
                     (created[0].id,))
    env = os.environ.copy()
    env.update(DEMO_COMPANY_ID=company, DEMO_CLIENT_ID=client.id,
               DEMO_ADMIN_ID=admin.id, DEMO_TECH_ID=technician.id,
               DEMO_TECH_NAME=technician.name)
    script = """
import os
from scripts.seed_demo_tickets import seed_demo_tickets
assert seed_demo_tickets(os.environ['DEMO_COMPANY_ID'], os.environ['DEMO_CLIENT_ID'],
    os.environ['DEMO_ADMIN_ID'], os.environ['DEMO_TECH_ID'], os.environ['DEMO_TECH_NAME']) == []
"""
    result = subprocess.run([sys.executable, "-c", script], env=env,
                            capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    preserved = InMemoryTicketRepository().find_by_id(created[0].id)
    assert (preserved.status, preserved.title) == ("Cerrado", "Progreso")
    assert InMemoryTicketRepository().find_by_id(ordinary.id).description == "Ticket normal"


def test_demo_ticket_write_failure_rolls_back_batch_and_assignments(sandbox):
    from scripts.seed_demo_tickets import seed_demo_tickets

    company = seed_demo_identity(_environment()).company_id
    client, admin, technician = _users()
    with sandbox.connect() as conn:
        conn.execute("""CREATE FUNCTION reject_demo_assignment() RETURNS trigger
            LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'assignment rejected'
            USING ERRCODE='23514'; END $$""")
        conn.execute("""CREATE CONSTRAINT TRIGGER reject_demo_assignment
            AFTER INSERT ON ticket_assignments DEFERRABLE INITIALLY DEFERRED
            FOR EACH ROW EXECUTE FUNCTION reject_demo_assignment()""")
    with pytest.raises(psycopg.errors.CheckViolation):
        seed_demo_tickets(company, client.id, admin.id, technician.id, technician.name)
    with sandbox.connect() as conn:
        assert conn.execute("SELECT count(*) AS n FROM tickets").fetchone()["n"] == 0
        assert conn.execute("SELECT count(*) AS n FROM demo_ticket_seeds").fetchone()["n"] == 0


def test_mapping_to_other_requester_is_rejected_without_modifying_ticket(sandbox):
    from scripts.seed_demo_tickets import seed_demo_tickets, SEED_KEYS
    from scripts.seed_demo_identity import DemoSeedConflict

    company = seed_demo_identity(_environment()).company_id
    client, admin, technician = _users()
    other = Ticket(str(uuid4()), "Ajeno", "Conservar", admin.id,
                   datetime.now(timezone.utc), company_id=company)
    InMemoryTicketRepository().add(other)
    with sandbox.connect() as conn:
        conn.execute("INSERT INTO demo_ticket_seeds(seed_key,ticket_id) VALUES (%s,%s)",
                     (SEED_KEYS[0], other.id))
    with pytest.raises(DemoSeedConflict):
        seed_demo_tickets(company, client.id, admin.id, technician.id, technician.name)
    assert InMemoryTicketRepository().find_by_id(other.id) == other
    with sandbox.connect() as conn:
        assert conn.execute("SELECT count(*) AS n FROM tickets").fetchone()["n"] == 1
