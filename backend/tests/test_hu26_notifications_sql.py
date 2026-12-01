"""C.2: notificaciones y marcas de lectura persistentes."""

from datetime import datetime, timezone
from uuid import uuid4
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
import psycopg

from test_hu26_ticket_modification_sql import ids, sandbox  # noqa: F401
from app.modules.tickets.application.notification_reads import (
    NotificationNotFoundError, mark_all_notifications_read, mark_notification_read,
)
from app.modules.tickets.domain.entities import TicketNotification
from app.modules.tickets.infrastructure.notification_repository import InMemoryNotificationRepository
from app.modules.tickets.infrastructure.ticket_repository import InMemoryTicketRepository


def _notification(ids):
    ticket, actor = ids
    company = InMemoryTicketRepository().find_by_id(ticket).company_id
    return TicketNotification(
        str(uuid4()), company, actor, ticket, "Título", "assigned", actor,
        datetime(2025, 1, 1, tzinfo=timezone.utc),
    )


def test_insert_order_and_read_marks_survive_instances(sandbox, ids):
    first, second = _notification(ids), _notification(ids)
    repo = InMemoryNotificationRepository()
    repo.add(first)
    repo.add(second)
    fresh = InMemoryNotificationRepository()
    assert fresh.list_by_recipient(first.recipient_id) == [second, first]
    assert fresh.list_by_company(first.company_id) == [second, first]
    read_at = datetime(2025, 2, 1, tzinfo=timezone.utc)
    assert mark_notification_read(first.id, first.recipient_id, fresh, read_at).read_at == read_at
    assert mark_notification_read(first.id, first.recipient_id, fresh).read_at == read_at
    assert InMemoryNotificationRepository().find_by_id(first.id).read_at == read_at
    assert mark_all_notifications_read(first.recipient_id, fresh, read_at) == 1
    assert mark_all_notifications_read(first.recipient_id, fresh, read_at) == 0
    with pytest.raises(NotificationNotFoundError):
        mark_notification_read(second.id, str(uuid4()), fresh)


@pytest.mark.parametrize("autocommit", [False, True])
def test_external_transaction_rollback(sandbox, ids, autocommit):
    item = _notification(ids)
    with sandbox.connect() as conn:
        conn.autocommit = autocommit
        InMemoryNotificationRepository().add(item, conn)
        assert InMemoryNotificationRepository().find_by_id(item.id) is None
        conn.rollback()
    assert InMemoryNotificationRepository().find_by_id(item.id) is None


def test_clear_does_not_remove_persistent_notifications(sandbox, ids):
    item = _notification(ids)
    repo = InMemoryNotificationRepository()
    repo.add(item)
    with pytest.raises(RuntimeError):
        repo.clear()
    assert repo.find_by_id(item.id) == item


def test_http_read_state_survives_new_process_and_rejects_other_user(sandbox, ids):
    from test_hu26_ticket_modification_sql import _real_http_sessions

    clients = _real_http_sessions(sandbox, ids)
    item = _notification(ids)
    InMemoryNotificationRepository().add(item)
    path = f"/api/notifications/{item.id}/read"
    assert clients["tech"].post(path).status_code == 404
    assert clients["outsider"].post(path).status_code == 404
    response = clients["admin"].post(path)
    assert response.status_code == 200, response.text
    read_at = response.json()["read_at"]
    assert read_at is not None
    assert clients["admin"].post(path).json()["read_at"] == read_at
    script = """
import json, os
from fastapi.testclient import TestClient
from app.main import app
c = TestClient(app)
assert c.post('/api/auth/login', json={'email':'admin@example.com','password':'TestingPassword123'}).status_code == 200
r = c.get('/api/notifications')
assert r.status_code == 200, r.text
print(json.dumps(r.json()))
"""
    result = subprocess.run([sys.executable, "-c", script], env=os.environ.copy(),
                            capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    recovered = next(row for row in json.loads(result.stdout) if row["id"] == item.id)
    assert recovered["read_at"] == read_at


def test_read_commit_failure_does_not_mark_notification(sandbox, ids):
    item = _notification(ids)
    repo = InMemoryNotificationRepository()
    repo.add(item)
    with sandbox.connect() as conn:
        conn.execute("""CREATE FUNCTION reject_notification_read() RETURNS trigger
            LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'read rejected'
            USING ERRCODE='23514'; END $$""")
        conn.execute("""CREATE CONSTRAINT TRIGGER reject_notification_read
            AFTER UPDATE ON ticket_notifications DEFERRABLE INITIALLY DEFERRED
            FOR EACH ROW EXECUTE FUNCTION reject_notification_read()""")
    with pytest.raises(psycopg.errors.CheckViolation):
        mark_notification_read(item.id, item.recipient_id, repo)
    assert InMemoryNotificationRepository().find_by_id(item.id).read_at is None


def test_concurrent_alerts_deduplicate_and_survive_new_process(sandbox, ids):
    barrier = Barrier(2)
    key = f"sla:{ids[0]}:same-event"

    def insert():
        item = _notification(ids)
        item.dedupe_key = key
        barrier.wait(timeout=10)
        return InMemoryNotificationRepository().add_if_new(item)

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(insert) for _ in range(2)]
        assert sorted(future.result(timeout=15) for future in futures) == [False, True]
    repo = InMemoryNotificationRepository()
    assert repo.find_by_dedupe_key(key) is not None
    script = """
import os
from app.modules.tickets.infrastructure.notification_repository import InMemoryNotificationRepository
repo = InMemoryNotificationRepository()
item = repo.find_by_dedupe_key(os.environ['TEST_DEDUPE_KEY'])
assert item is not None
assert repo.add_if_new(item) is False
"""
    env = os.environ.copy()
    env["TEST_DEDUPE_KEY"] = key
    result = subprocess.run([sys.executable, "-c", script], env=env,
                            capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    assert len(repo.list_by_recipient(ids[1])) == 1


def test_failed_alert_commit_does_not_consume_dedupe_key(sandbox, ids):
    item = _notification(ids)
    item.dedupe_key = f"sla:{ids[0]}:failed"
    with sandbox.connect() as conn:
        conn.execute("""CREATE FUNCTION reject_alert_commit() RETURNS trigger
            LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'alert rejected'
            USING ERRCODE='23514'; END $$""")
        conn.execute("""CREATE CONSTRAINT TRIGGER reject_alert_commit
            AFTER INSERT ON ticket_notifications DEFERRABLE INITIALLY DEFERRED
            FOR EACH ROW EXECUTE FUNCTION reject_alert_commit()""")
    with pytest.raises(psycopg.errors.CheckViolation):
        InMemoryNotificationRepository().add_if_new(item)
    assert InMemoryNotificationRepository().find_by_dedupe_key(item.dedupe_key) is None


def test_concurrent_http_sla_alerts_are_unique_and_tenant_isolated(sandbox, ids):
    from test_hu26_ticket_modification_sql import _real_http_sessions

    ticket_id, _ = ids
    clients = _real_http_sessions(sandbox, ids)
    with sandbox.connect() as conn:
        conn.execute(
            "UPDATE tickets SET priority='Alta',created_at='2025-01-01T00:00:00Z' WHERE id=%s",
            (ticket_id,),
        )
    barrier = Barrier(2)

    def fetch(role):
        barrier.wait(timeout=10)
        return clients[role].get("/api/notifications")

    with ThreadPoolExecutor(max_workers=2) as executor:
        responses = [executor.submit(fetch, role) for role in ("admin", "tech")]
        assert [r.result(timeout=20).status_code for r in responses] == [200, 200]
    first = clients["admin"].get("/api/notifications").json()
    second = clients["admin"].get("/api/notifications").json()
    assert len(first) == len(second) == 2
    assert {item["id"] for item in first} == {item["id"] for item in second}
    assert clients["outsider"].get("/api/notifications").json() == []


@pytest.mark.parametrize("operation", ["assign", "status", "reopen"])
def test_ticket_and_notification_roll_back_together_on_notification_commit_failure(
    sandbox, ids, operation
):
    from test_hu26_ticket_modification_sql import _real_http_sessions
    from app.modules.tickets.infrastructure.assignment_log import InMemoryAssignmentLog
    from app.modules.tickets.infrastructure.ticket_modification_log import InMemoryTicketModificationLog

    ticket_id, _ = ids
    clients = _real_http_sessions(sandbox, ids)
    with sandbox.connect() as conn:
        tech = conn.execute("SELECT id::text AS id FROM users WHERE email='tech@example.com'").fetchone()["id"]
        if operation == "assign":
            conn.execute("UPDATE tickets SET assignee_id=NULL WHERE id=%s", (ticket_id,))
        if operation == "reopen":
            conn.execute("UPDATE tickets SET status='Cerrado' WHERE id=%s", (ticket_id,))
        conn.execute("""CREATE FUNCTION reject_ticket_notification() RETURNS trigger
            LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'notification rejected'
            USING ERRCODE='23514'; END $$""")
        conn.execute("""CREATE CONSTRAINT TRIGGER reject_ticket_notification
            AFTER INSERT ON ticket_notifications DEFERRABLE INITIALLY DEFERRED
            FOR EACH ROW EXECUTE FUNCTION reject_ticket_notification()""")
    path = f"/api/tickets/{ticket_id}"
    if operation == "assign":
        response = clients["admin"].put(path + "/assignee", json={"assignee_id": tech})
    elif operation == "status":
        response = clients["admin"].put(path + "/status", json={"status": "En progreso"})
    else:
        response = clients["admin"].post(path + "/reopen")
    assert response.status_code == 500
    ticket = InMemoryTicketRepository().find_by_id(ticket_id)
    assert ticket.status == ("Cerrado" if operation == "reopen" else "Abierto")
    assert ticket.assignee_id == (None if operation == "assign" else tech)
    assert InMemoryAssignmentLog().list_by_ticket(ticket_id) == []
    assert InMemoryTicketModificationLog().list_by_ticket(ticket_id) == []
    assert InMemoryNotificationRepository().count() == 0


def test_http_ticket_notification_survives_new_process(sandbox, ids):
    from test_hu26_ticket_modification_sql import _real_http_sessions

    ticket_id, _ = ids
    clients = _real_http_sessions(sandbox, ids)
    response = clients["admin"].put(
        f"/api/tickets/{ticket_id}/status", json={"status": "En progreso"}
    )
    assert response.status_code == 200, response.text
    script = """
import json
from fastapi.testclient import TestClient
from app.main import app
client = TestClient(app)
assert client.post('/api/auth/login', json={'email':'tech@example.com','password':'TestingPassword123'}).status_code == 200
r = client.get('/api/notifications')
assert r.status_code == 200, r.text
print(json.dumps(r.json()))
"""
    result = subprocess.run([sys.executable, "-c", script], env=os.environ.copy(),
                            capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    notifications = json.loads(result.stdout)
    assert len(notifications) == 1
    assert notifications[0]["ticket"]["id"] == ticket_id
    assert notifications[0]["new_value"] == "En progreso"
