"""C.1: configuración SLA persistente, sin tocar datos operativos."""

import json
import os
import subprocess
import sys

import pytest
import psycopg

from test_hu26_ticket_modification_sql import ids, sandbox  # noqa: F401
from app.modules.sla.domain.policy_config import DEFAULT_SLA_TARGET_MINUTES
from app.modules.sla.infrastructure.sla_policy_repository import InMemorySlaPolicyRepository


def test_global_policy_persists_across_instances(sandbox):
    first = InMemorySlaPolicyRepository()
    assert first.get_all() == DEFAULT_SLA_TARGET_MINUTES
    updated = {"Crítica": 60, "Alta": 180, "Media": 360, "Baja": 720}
    first.replace(updated)
    assert InMemorySlaPolicyRepository().get_all() == updated
    assert InMemorySlaPolicyRepository().get_target_minutes("Alta") == 180


def test_company_scope_preserves_existing_sql_policies(sandbox, ids):
    from app.modules.tickets.infrastructure.ticket_repository import InMemoryTicketRepository
    company = InMemoryTicketRepository().find_by_id(ids[0]).company_id
    repo = InMemorySlaPolicyRepository()
    updated = {"Crítica": 61, "Alta": 181, "Media": 361, "Baja": 721}
    repo.replace(updated, company_id=company)
    assert InMemorySlaPolicyRepository().get_all(company) == updated
    assert InMemorySlaPolicyRepository().get_all() == DEFAULT_SLA_TARGET_MINUTES
    with sandbox.connect() as conn:
        rows = conn.execute(
            "SELECT priority,target_minutes FROM sla_policies WHERE company_id=%s", (company,)
        ).fetchall()
    assert {row["priority"]: row["target_minutes"] for row in rows} == updated


def test_failure_does_not_publish_partial_policy_or_fallback(sandbox):
    repo = InMemorySlaPolicyRepository()
    updated = {"Crítica": 60, "Alta": 180, "Media": 360, "Baja": 720}
    with sandbox.connect() as conn:
        conn.execute("""CREATE FUNCTION reject_sla_commit() RETURNS trigger
            LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'policy rejected'
            USING ERRCODE='23514'; END $$""")
        conn.execute("""CREATE CONSTRAINT TRIGGER reject_sla_commit
            AFTER INSERT OR UPDATE ON sla_global_policy DEFERRABLE INITIALLY DEFERRED
            FOR EACH ROW EXECUTE FUNCTION reject_sla_commit()""")
    with pytest.raises(psycopg.errors.CheckViolation):
        repo.replace(updated)
    assert InMemorySlaPolicyRepository().get_all() == DEFAULT_SLA_TARGET_MINUTES


def test_reset_cannot_modify_persistent_data(sandbox):
    with pytest.raises(RuntimeError):
        InMemorySlaPolicyRepository().reset()


def test_http_policy_is_available_after_restart_and_role_checked(sandbox, ids):
    from test_hu26_ticket_modification_sql import _real_http_sessions

    clients = _real_http_sessions(sandbox, ids)
    payload = {"Crítica": 1, "Alta": 3, "Media": 6, "Baja": 12}
    assert clients["tech"].put("/api/sla/policies", json=payload).status_code == 404
    response = clients["admin"].put("/api/sla/policies", json=payload)
    assert response.status_code == 200, response.text
    script = """
import json
from fastapi.testclient import TestClient
from app.main import app
client = TestClient(app)
assert client.post('/api/auth/login', json={'email':'admin@example.com','password':'TestingPassword123'}).status_code == 200
response = client.get('/api/sla/policies')
assert response.status_code == 200
print(json.dumps(response.json()))
"""
    result = subprocess.run([sys.executable, "-c", script], env=os.environ.copy(),
                            capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    assert {row["priority"]: row["hours"] for row in json.loads(result.stdout)} == payload


def test_policy_change_does_not_change_frozen_ticket_target(sandbox, ids):
    from test_hu26_ticket_modification_sql import _real_http_sessions
    from app.modules.tickets.infrastructure.ticket_repository import InMemoryTicketRepository

    ticket_id, _ = ids
    client = _real_http_sessions(sandbox, ids)["admin"]
    root = f"/api/tickets/{ticket_id}"
    assert client.put(root + "/priority", json={"priority": "Alta"}).status_code == 200
    for status in ("En progreso", "Resuelto"):
        assert client.put(root + "/status", json={"status": status}).status_code == 200
    frozen = InMemoryTicketRepository().find_by_id(ticket_id).resolved_target_minutes
    assert frozen == DEFAULT_SLA_TARGET_MINUTES["Alta"]
    assert client.put("/api/sla/policies", json={
        "Crítica": 1, "Alta": 3, "Media": 6, "Baja": 12,
    }).status_code == 200
    assert InMemoryTicketRepository().find_by_id(ticket_id).resolved_target_minutes == frozen
