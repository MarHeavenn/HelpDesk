"""B.III.5: alta HTTP SQL con revalidación bajo bloqueo."""

import pytest

from test_hu26_ticket_modification_sql import _real_http_sessions, ids, sandbox  # noqa: F401
from app.modules.tickets.infrastructure.ticket_comment_repository import (
    InMemoryTicketCommentRepository,
)
from app.modules.tickets.infrastructure.ticket_repository import InMemoryTicketRepository


def test_real_http_comment_persists_and_enforces_permissions(sandbox, ids):
    ticket_id, _ = ids
    clients = _real_http_sessions(sandbox, ids)
    path = f"/api/tickets/{ticket_id}/comments"
    for role in ("client", "outsider"):
        assert clients[role].post(path, json={"body": "no permitido"}).status_code == 404
    response = clients["tech"].post(path, json={"body": "  Seguimiento  "})
    assert response.status_code == 201, response.text
    comments = InMemoryTicketCommentRepository().list_by_ticket(ticket_id)
    assert len(comments) == 1
    assert comments[0].body == "Seguimiento"
    assert comments[0].author_id == InMemoryTicketRepository().find_by_id(ticket_id).assignee_id
    assert clients["admin"].get(path).json()[0]["body"] == "Seguimiento"


@pytest.mark.parametrize("change, expected", [
    ("status='Cerrado'", 409),
    ("assignee_id=NULL", 404),
])
def test_http_rechecks_ticket_changed_before_lock(sandbox, ids, monkeypatch, change, expected):
    ticket_id, _ = ids
    clients = _real_http_sessions(sandbox, ids)
    original = InMemoryTicketRepository.find_by_id_for_update

    def change_before_lock(self, identifier, conn):
        with sandbox.connect() as other:
            other.execute(f"UPDATE tickets SET {change} WHERE id=%s", (ticket_id,))
        return original(self, identifier, conn)

    monkeypatch.setattr(InMemoryTicketRepository, "find_by_id_for_update", change_before_lock)
    response = clients["tech"].post(
        f"/api/tickets/{ticket_id}/comments", json={"body": "No debe guardarse"}
    )
    assert response.status_code == expected
    assert InMemoryTicketCommentRepository().list_by_ticket(ticket_id) == []


def test_real_http_failed_commit_does_not_leave_comment(sandbox, ids):
    ticket_id, _ = ids
    clients = _real_http_sessions(sandbox, ids)
    with sandbox.connect() as conn:
        conn.execute("""CREATE FUNCTION reject_comment_commit() RETURNS trigger
            LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'comment rejected'
            USING ERRCODE='23514'; END $$""")
        conn.execute("""CREATE CONSTRAINT TRIGGER reject_comment_commit
            AFTER INSERT ON ticket_comments DEFERRABLE INITIALLY DEFERRED
            FOR EACH ROW EXECUTE FUNCTION reject_comment_commit()""")
    response = clients["admin"].post(
        f"/api/tickets/{ticket_id}/comments", json={"body": "No debe guardarse"}
    )
    assert response.status_code == 500
    assert InMemoryTicketCommentRepository().list_by_ticket(ticket_id) == []
