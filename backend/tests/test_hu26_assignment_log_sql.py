"""B.III.2: registro SQL de asignaciones en esquema aislado."""

from datetime import datetime, timezone
from uuid import uuid4

import psycopg
import pytest

from test_hu26_ticket_modification_sql import ids, sandbox  # noqa: F401
from app.modules.tickets.domain.entities import AssignmentRecord
from app.modules.tickets.infrastructure.assignment_log import InMemoryAssignmentLog


def _record(ids):
    ticket, actor = ids
    return AssignmentRecord(ticket, None, actor, actor, datetime(2025, 1, 1, tzinfo=timezone.utc))


def test_confirmed_records_are_read_by_new_instance_in_insertion_order(sandbox, ids):
    first = _record(ids)
    second = AssignmentRecord(first.ticket_id, first.new_assignee_id, first.new_assignee_id,
                              first.actor_id, first.assigned_at)
    log = InMemoryAssignmentLog()
    log.add(first)
    log.add(second)
    assert InMemoryAssignmentLog().list_by_ticket(first.ticket_id) == [first, second]
    assert log._records == []
    assert log.count() == 2


@pytest.mark.parametrize("autocommit", [False, True])
def test_external_transaction_owns_commit_and_rollback(sandbox, ids, autocommit):
    item = _record(ids)
    with sandbox.connect() as conn:
        conn.autocommit = autocommit
        InMemoryAssignmentLog().add(item, conn)
        assert InMemoryAssignmentLog().list_by_ticket(item.ticket_id) == []
        conn.rollback()
    assert InMemoryAssignmentLog().list_by_ticket(item.ticket_id) == []


def test_database_failure_never_falls_back_to_memory(sandbox, ids):
    item = _record(ids)
    invalid = AssignmentRecord(item.ticket_id, None, str(uuid4()), item.actor_id, item.assigned_at)
    log = InMemoryAssignmentLog()
    with pytest.raises(psycopg.errors.ForeignKeyViolation):
        log.add(invalid)
    assert log._records == []
    assert log.list_by_ticket(item.ticket_id) == []


def test_clear_never_deletes_sql_rows(sandbox, ids):
    item = _record(ids)
    log = InMemoryAssignmentLog()
    log.add(item)
    with pytest.raises(RuntimeError):
        log.clear()
    assert log.list_by_ticket(item.ticket_id) == [item]


def test_invalid_identifier_is_empty(sandbox):
    assert InMemoryAssignmentLog().list_by_ticket("not-a-uuid") == []


def test_persistent_assignment_commits_ticket_and_log_and_noop(sandbox, ids):
    from types import SimpleNamespace
    from app.modules.tickets.application.assign_ticket import assign_persistent_ticket
    from app.modules.tickets.infrastructure.ticket_repository import InMemoryTicketRepository

    ticket_id, actor = ids
    ticket = InMemoryTicketRepository().find_by_id(ticket_id)
    events = []
    args = dict(ticket_id=ticket_id, technician_id=actor, actor_id=actor,
                actor_role="administrador", actor_company_id=ticket.company_id,
                resolve_technician=lambda _: SimpleNamespace(id=actor, name="Técnico"),
                notify=lambda **event: events.append(event))
    assign_persistent_ticket(**args)
    assign_persistent_ticket(**args)
    assert InMemoryTicketRepository().find_by_id(ticket_id).assignee_id == actor
    assert len(InMemoryAssignmentLog().list_by_ticket(ticket_id)) == 1
    assert len(events) == 1


def test_persistent_assignment_rolls_back_on_log_failure(sandbox, ids, monkeypatch):
    from types import SimpleNamespace
    from app.modules.tickets.application.assign_ticket import assign_persistent_ticket
    from app.modules.tickets.infrastructure.ticket_repository import InMemoryTicketRepository

    ticket_id, actor = ids
    ticket = InMemoryTicketRepository().find_by_id(ticket_id)
    events = []
    def fail(*args, **kwargs):
        raise RuntimeError("fallo de escritura")
    monkeypatch.setattr(InMemoryAssignmentLog, "add", fail)
    with pytest.raises(RuntimeError):
        assign_persistent_ticket(
            ticket_id=ticket_id, technician_id=actor, actor_id=actor,
            actor_role="administrador", actor_company_id=ticket.company_id,
            resolve_technician=lambda _: SimpleNamespace(id=actor, name="Técnico"),
            notify=lambda **event: events.append(event))
    assert InMemoryTicketRepository().find_by_id(ticket_id).assignee_id is None
    assert events == []


def test_real_http_assignment_is_persisted_once_and_authorized(sandbox, ids, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    from test_hu26_ticket_modification_sql import _real_http_sessions
    from app.modules.tickets.infrastructure.ticket_repository import InMemoryTicketRepository
    import app.modules.tickets.interface.router as routes

    ticket_id, _ = ids
    clients = _real_http_sessions(sandbox, ids)
    with sandbox.connect() as conn:
        technician = conn.execute(
            "SELECT id::text AS id FROM users WHERE email='tech@example.com'"
        ).fetchone()["id"]
        conn.execute("UPDATE tickets SET assignee_id=NULL WHERE id=%s", (ticket_id,))
    path = f"/api/tickets/{ticket_id}/assignee"
    body = {"assignee_id": technician}
    assert clients["client"].put(path, json=body).status_code == 404
    assert clients["tech"].put(path, json=body).status_code == 404
    assert clients["outsider"].put(path, json=body).status_code == 404
    barrier = Barrier(2)

    def assign():
        barrier.wait(timeout=10)
        return clients["admin"].put(path, json=body)

    with ThreadPoolExecutor(max_workers=2) as executor:
        responses = [executor.submit(assign) for _ in range(2)]
        assert [response.result(timeout=20).status_code for response in responses] == [200, 200]
    assert InMemoryTicketRepository().find_by_id(ticket_id).assignee_id == technician
    assert len(InMemoryAssignmentLog().list_by_ticket(ticket_id)) == 1
    from app.modules.tickets.infrastructure.notification_repository import InMemoryNotificationRepository
    assert len(InMemoryNotificationRepository().list_by_recipient(technician)) == 1


def test_real_http_commit_failure_rolls_back_assignment_and_notification(sandbox, ids, monkeypatch):
    from test_hu26_ticket_modification_sql import _real_http_sessions
    from app.modules.tickets.infrastructure.ticket_repository import InMemoryTicketRepository
    import app.modules.tickets.interface.router as routes

    ticket_id, _ = ids
    clients = _real_http_sessions(sandbox, ids)
    with sandbox.connect() as conn:
        technician = conn.execute(
            "SELECT id::text AS id FROM users WHERE email='tech@example.com'"
        ).fetchone()["id"]
        conn.execute("UPDATE tickets SET assignee_id=NULL WHERE id=%s", (ticket_id,))
        conn.execute("""CREATE FUNCTION reject_assignment_commit() RETURNS trigger
            LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'assignment rejected'
            USING ERRCODE='23514'; END $$""")
        conn.execute("""CREATE CONSTRAINT TRIGGER reject_assignment_commit
            AFTER INSERT ON ticket_assignments DEFERRABLE INITIALLY DEFERRED
            FOR EACH ROW EXECUTE FUNCTION reject_assignment_commit()""")
    response = clients["admin"].put(
        f"/api/tickets/{ticket_id}/assignee", json={"assignee_id": technician}
    )
    assert response.status_code == 500
    assert InMemoryTicketRepository().find_by_id(ticket_id).assignee_id is None
    assert InMemoryAssignmentLog().list_by_ticket(ticket_id) == []
    from app.modules.tickets.infrastructure.notification_repository import InMemoryNotificationRepository
    assert InMemoryNotificationRepository().count() == 0


def test_http_rechecks_closed_ticket_after_initial_authorization(sandbox, ids, monkeypatch):
    from test_hu26_ticket_modification_sql import _real_http_sessions
    from app.modules.tickets.infrastructure.ticket_repository import InMemoryTicketRepository
    import app.modules.tickets.interface.router as routes

    ticket_id, _ = ids
    clients = _real_http_sessions(sandbox, ids)
    with sandbox.connect() as conn:
        technician = conn.execute(
            "SELECT id::text AS id FROM users WHERE email='tech@example.com'"
        ).fetchone()["id"]
        conn.execute("UPDATE tickets SET assignee_id=NULL WHERE id=%s", (ticket_id,))
    resolve = routes.get_technician_assignment_candidate

    def close_before_lock(*args):
        candidate = resolve(*args)
        with sandbox.connect() as conn:
            conn.execute("UPDATE tickets SET status='Cerrado' WHERE id=%s", (ticket_id,))
        return candidate

    monkeypatch.setattr(routes, "get_technician_assignment_candidate", close_before_lock)
    response = clients["admin"].put(
        f"/api/tickets/{ticket_id}/assignee", json={"assignee_id": technician}
    )
    assert response.status_code == 409
    assert InMemoryTicketRepository().find_by_id(ticket_id).assignee_id is None
    assert InMemoryAssignmentLog().list_by_ticket(ticket_id) == []


def test_real_http_reassignment_records_previous_technician(sandbox, ids, monkeypatch):
    from test_hu26_ticket_modification_sql import _real_http_sessions
    from app.modules.tickets.infrastructure.ticket_repository import InMemoryTicketRepository
    import app.modules.tickets.interface.router as routes

    ticket_id, _ = ids
    clients = _real_http_sessions(sandbox, ids)
    company = InMemoryTicketRepository().find_by_id(ticket_id).company_id
    other = str(uuid4())
    with sandbox.connect() as conn:
        previous = conn.execute(
            "SELECT id::text AS id FROM users WHERE email='tech@example.com'"
        ).fetchone()["id"]
        conn.execute(
            "INSERT INTO users(id,company_id,name,email,password_hash,role,status) "
            "VALUES (%s,%s,'Otro técnico','another@example.com','hash','tecnico','active')",
            (other, company),
        )
    events = []
    monkeypatch.setattr(routes, "notify_ticket_event", lambda **event: events.append(event))
    response = clients["admin"].put(
        f"/api/tickets/{ticket_id}/assignee", json={"assignee_id": other}
    )
    assert response.status_code == 200, response.text
    assert InMemoryTicketRepository().find_by_id(ticket_id).assignee_id == other
    records = InMemoryAssignmentLog().list_by_ticket(ticket_id)
    assert len(records) == 1
    assert (records[0].previous_assignee_id, records[0].new_assignee_id) == (previous, other)
    from app.modules.tickets.infrastructure.notification_repository import InMemoryNotificationRepository
    assert len(InMemoryNotificationRepository().list_by_recipient(other)) == 1
