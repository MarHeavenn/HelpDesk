"""B.III.1: migración de fuentes del historial en esquema aislado."""

import os
import uuid

import pytest

from hu26_sql_support import IsolatedPostgres
from migrations import run as migration_runner


@pytest.fixture
def legacy_sandbox(monkeypatch):
    dsn = os.environ.get("HU26_TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("B.III.1 requiere PostgreSQL aislado")
    files = migration_runner.migration_files()
    monkeypatch.setattr(
        migration_runner, "migration_files",
        lambda: [path for path in files if not path.name.startswith("010_")],
    )
    with IsolatedPostgres(dsn) as isolated:
        yield isolated, files


def test_upgrade_preserves_legacy_comments_and_does_not_invent_order(
    legacy_sandbox, monkeypatch,
):
    sandbox, _ = legacy_sandbox
    company, user, ticket, comment = (str(uuid.uuid4()) for _ in range(4))
    with sandbox.connect() as conn:
        conn.execute("INSERT INTO companies(id,name,name_normalized) VALUES (%s,%s,%s)",
                     (company, "Empresa", "empresa"))
        conn.execute(
            "INSERT INTO users(id,company_id,name,email,password_hash,role,status) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s)",
            (user, company, "Usuario", "history@example.com", "hash", "tecnico", "active"),
        )
        conn.execute("INSERT INTO tickets(id,company_id,requester_id,title,description) "
                     "VALUES (%s,%s,%s,%s,%s)",
                     (ticket, company, user, "Original", "Detalle"))
        conn.execute("INSERT INTO ticket_comments(id,ticket_id,author_id,body) "
                     "VALUES (%s,%s,%s,%s)", (comment, ticket, user, "Texto anterior"))
        before = conn.execute("SELECT * FROM ticket_comments WHERE id=%s", (comment,)).fetchone()
    monkeypatch.setattr(
        migration_runner, "migration_files",
        lambda: sorted(migration_runner.MIGRATIONS_DIR.glob("[0-9][0-9][0-9]_*.sql")),
    )
    with sandbox.connect() as conn:
        assert migration_runner.apply_migrations(conn) == ["010_ticket_history_sources.sql"]
        row = conn.execute("SELECT * FROM ticket_comments WHERE id=%s", (comment,)).fetchone()
        assert {key: row[key] for key in before} == before
        assert row["registration_order"] is None
        assert conn.execute("SELECT count(*) AS n FROM ticket_assignments").fetchone()["n"] == 0
        assert migration_runner.apply_migrations(conn) == []


def test_clean_install_has_assignment_table_and_comment_order(legacy_sandbox, monkeypatch):
    sandbox, _ = legacy_sandbox
    monkeypatch.setattr(
        migration_runner, "migration_files",
        lambda: sorted(migration_runner.MIGRATIONS_DIR.glob("[0-9][0-9][0-9]_*.sql")),
    )
    with sandbox.connect() as conn:
        migration_runner.apply_migrations(conn)
        assert conn.execute("SELECT to_regclass('ticket_assignments') AS name").fetchone()["name"]
        assert conn.execute(
            "SELECT column_default FROM information_schema.columns "
            "WHERE table_schema=current_schema() AND table_name='ticket_comments' "
            "AND column_name='registration_order'"
        ).fetchone()["column_default"] is not None


def test_clean_install_applies_history_migration():
    dsn = os.environ.get("HU26_TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("B.III.1 requiere PostgreSQL aislado")
    with IsolatedPostgres(dsn) as sandbox, sandbox.connect() as conn:
        assert conn.execute(
            "SELECT version FROM schema_migrations WHERE version=%s",
            ("010_ticket_history_sources.sql",),
        ).fetchone()
        assert migration_runner.apply_migrations(conn) == []
