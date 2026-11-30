"""B.IV: consumidores HTTP tras mutaciones SQL reales."""

from test_hu26_ticket_modification_sql import _real_http_sessions, ids, sandbox  # noqa: F401


def test_lists_and_metrics_reflect_committed_ticket_lifecycle(sandbox, ids):
    ticket_id, _ = ids
    clients = _real_http_sessions(sandbox, ids)
    admin, outsider = clients["admin"], clients["outsider"]
    root = f"/api/tickets/{ticket_id}"
    assert admin.put(root + "/priority", json={"priority": "Alta"}).status_code == 200
    for status in ("En progreso", "Resuelto"):
        response = admin.put(root + "/status", json={"status": status})
        assert response.status_code == 200, response.text

    listing = admin.get("/api/tickets/all")
    assert listing.status_code == 200
    row = next(row for row in listing.json() if row["id"] == ticket_id)
    assert set(row) == {"id", "title", "priority", "status", "assignee",
                        "requester", "created_at", "sla"}
    assert row["priority"] == "Alta" and row["status"] == "Resuelto"
    assert all(row["id"] != ticket_id for row in outsider.get("/api/tickets/all").json())
    assert clients["tech"].get("/api/dashboard/support-metrics").status_code == 404
    metrics = admin.get("/api/dashboard/support-metrics")
    assert metrics.status_code == 200
    assert metrics.json()["total_tickets"] == 1
    assert metrics.json()["resolved_tickets"] == 1
    assert metrics.json()["resolution_sample_size"] == 1
    assert metrics.json()["sla_sample_size"] == 1
    assert outsider.get("/api/dashboard/support-metrics").json()["total_tickets"] == 0

    assert admin.post(root + "/reopen").status_code == 409  # Solo se reabre cerrado.
    assert admin.put(root + "/status", json={"status": "Cerrado"}).status_code == 200
    assert admin.post(root + "/reopen").status_code == 200
    reopened = admin.get("/api/dashboard/support-metrics").json()
    assert reopened["pending_tickets"] == 1
    assert reopened["resolved_tickets"] == 0
    assert reopened["sla_sample_size"] == 0
