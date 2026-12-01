"""B.III.4: comentarios persistentes en PostgreSQL aislado."""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

import psycopg
import pytest

from test_hu26_ticket_modification_sql import ids, sandbox  # noqa: F401
from app.modules.tickets.domain.entities import TicketComment
from app.modules.tickets.infrastructure.ticket_comment_repository import (
    InMemoryTicketCommentRepository,
)


def comment(ids, *, when=None):
    ticket, author = ids
    return TicketComment(str(uuid4()), ticket, author, "Seguimiento",
                         when or datetime(2025, 1, 1, tzinfo=timezone.utc))


def test_sql_comments_preserve_fields_and_order_across_instances(sandbox, ids):
    earlier = comment(ids)
    first = comment(ids, when=earlier.created_at + timedelta(days=1))
    second = comment(ids, when=first.created_at)
    repo = InMemoryTicketCommentRepository()
    for item in (first, second, earlier):
        repo.add(item)
    assert InMemoryTicketCommentRepository().list_by_ticket(ids[0]) == [earlier, first, second]
    assert repo.count() == 3
    assert repo._by_id == {}
    assert repo.list_by_ticket(str(uuid4())) == []
    assert repo.list_by_ticket("invalido") == []


@pytest.mark.parametrize("autocommit", [False, True])
def test_external_connection_remains_uncommitted_and_rolls_back(sandbox, ids, autocommit):
    item = comment(ids)
    with sandbox.connect() as conn:
        conn.autocommit = autocommit
        InMemoryTicketCommentRepository().add(item, conn)
        assert InMemoryTicketCommentRepository().list_by_ticket(item.ticket_id) == []
        conn.rollback()
    assert InMemoryTicketCommentRepository().list_by_ticket(item.ticket_id) == []


def test_legacy_comment_is_preserved_without_inventing_registration_order(sandbox, ids):
    item = comment(ids)
    with sandbox.connect() as conn:
        conn.execute(
            """INSERT INTO ticket_comments(id,ticket_id,author_id,body,created_at,registration_order)
               VALUES (%s,%s,%s,%s,%s,NULL)""",
            (item.id, item.ticket_id, item.author_id, item.body, item.created_at),
        )
    assert InMemoryTicketCommentRepository().list_by_ticket(item.ticket_id) == [item]
    with sandbox.connect() as conn:
        assert conn.execute(
            "SELECT registration_order FROM ticket_comments WHERE id=%s", (item.id,)
        ).fetchone()["registration_order"] is None


def test_cross_company_author_is_rejected_without_memory_fallback(sandbox, ids):
    item = comment(ids)
    company, outsider = str(uuid4()), str(uuid4())
    with sandbox.connect() as conn:
        conn.execute("INSERT INTO companies(id,name,name_normalized) VALUES (%s,'Otra','otra')",
                     (company,))
        conn.execute(
            "INSERT INTO users(id,company_id,name,email,password_hash,role,status) "
            "VALUES (%s,%s,'Ajeno','outside@example.test','hash','tecnico','active')",
            (outsider, company),
        )
    item.author_id = outsider
    repo = InMemoryTicketCommentRepository()
    with pytest.raises(psycopg.Error):
        repo.add(item)
    assert repo._by_id == {}
    assert repo.list_by_ticket(item.ticket_id) == []


def test_clear_does_not_delete_sql_comments(sandbox, ids):
    item = comment(ids)
    repo = InMemoryTicketCommentRepository()
    repo.add(item)
    with pytest.raises(RuntimeError):
        repo.clear()
    assert repo.list_by_ticket(item.ticket_id) == [item]
