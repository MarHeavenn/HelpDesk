"""B.III.6: historial integrado HTTP contra fuentes SQL confirmadas."""

import json
import os
import subprocess
import sys

from test_hu26_ticket_modification_sql import _real_http_sessions, ids, sandbox  # noqa: F401


def test_history_survives_new_process_and_enforces_visibility(sandbox, ids):
    ticket_id, _ = ids
    clients = _real_http_sessions(sandbox, ids)
    with sandbox.connect() as conn:
        technician = conn.execute(
            "SELECT id::text AS id FROM users WHERE email='tech@example.com'"
        ).fetchone()["id"]
        conn.execute("UPDATE tickets SET assignee_id=NULL WHERE id=%s", (ticket_id,))

    root = f"/api/tickets/{ticket_id}"
    admin = clients["admin"]
    for path, body in (
        ("/assignee", {"assignee_id": technician}),
        ("/priority", {"priority": "Alta"}),
        ("/status", {"status": "En progreso"}),
    ):
        response = admin.put(root + path, json=body)
        assert response.status_code == 200, response.text
    for body in ("Primer comentario", "Segundo comentario"):
        response = admin.post(root + "/comments", json={"body": body})
        assert response.status_code == 201, response.text
    for status in ("Resuelto", "Cerrado"):
        response = admin.put(root + "/status", json={"status": status})
        assert response.status_code == 200, response.text
    original = admin.get(root).json()
    original_comments = admin.get(root + "/comments").json()
    original_metrics = admin.get("/api/dashboard/support-metrics").json()
    original_history = admin.get(root + "/history").json()
    assert clients["client"].get(root + "/history").status_code == 404
    assert clients["outsider"].get(root + "/history").status_code == 404
    assert clients["tech"].get(root + "/history").status_code == 200

    code = """
import json, os
from fastapi.testclient import TestClient
from app.main import app
from app.modules.tickets.infrastructure.ticket_repository import InMemoryTicketRepository
client = TestClient(app)
login = client.post('/api/auth/login', json={'email':'admin@example.com', 'password':'TestingPassword123'})
assert login.status_code == 200, login.text
response = client.get('/api/tickets/' + os.environ['HU26_HISTORY_TICKET'] + '/history')
assert response.status_code == 200, response.text
root = '/api/tickets/' + os.environ['HU26_HISTORY_TICKET']
data = {
    'history': response.json(),
    'ticket': client.get(root).json(),
    'comments': client.get(root + '/comments').json(),
    'list': client.get('/api/tickets/all').json(),
    'metrics': client.get('/api/dashboard/support-metrics').json(),
    'target': InMemoryTicketRepository().find_by_id(os.environ['HU26_HISTORY_TICKET']).resolved_target_minutes,
}
data['reopen_status'] = client.post(root + '/reopen').status_code
data['reopened'] = client.get(root).json()
data['target_after_reopen'] = InMemoryTicketRepository().find_by_id(os.environ['HU26_HISTORY_TICKET']).resolved_target_minutes
print(json.dumps(data))
"""
    env = os.environ.copy()
    env["HU26_HISTORY_TICKET"] = ticket_id
    result = subprocess.run(
        [sys.executable, "-c", code], env=env, capture_output=True, text=True, timeout=30
    )
    assert result.returncode == 0, result.stderr
    recovered = json.loads(result.stdout)
    events = recovered["history"]
    assert events == original_history
    assert recovered["ticket"] == original
    assert recovered["comments"] == original_comments
    assert recovered["metrics"] == original_metrics
    assert next(row for row in recovered["list"] if row["id"] == ticket_id)["status"] == "Cerrado"
    assert [event["action"] for event in events] == [
        "ticket_created", "technician_assigned", "priority_changed",
        "status_changed", "comment_added", "comment_added",
        "status_changed", "status_changed",
    ]
    assert [event["comment"] for event in events[4:6]] == [
        "Primer comentario", "Segundo comentario",
    ]
    assert events[1]["new_assignee"]["id"] == technician
    assert events[2]["new_value"] == "Alta"
    assert events[3]["new_value"] == "En progreso"
    assert recovered["ticket"]["resolved_at"] is not None
    assert recovered["target"] == 240
    assert recovered["reopen_status"] == 200
    assert recovered["reopened"]["status"] == "Abierto"
    assert recovered["reopened"]["resolved_at"] is None
    assert recovered["target_after_reopen"] is None
