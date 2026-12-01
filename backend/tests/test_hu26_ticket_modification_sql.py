"""B.II.1: registro de modificaciones en PostgreSQL aislado."""

import os
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from threading import Barrier

import pytest
import psycopg

from hu26_sql_support import IsolatedPostgres
from app.modules.tickets.domain.entities import TicketModification
from app.modules.tickets.infrastructure.ticket_modification_log import (
    InMemoryTicketModificationLog,
)
from app.modules.tickets.infrastructure.ticket_repository import InMemoryTicketRepository
from migrations.run import apply_migrations
from migrations import run as migration_runner


@pytest.fixture
def sandbox(monkeypatch):
    dsn = os.environ.get("HU26_TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("B.II.1 requiere PostgreSQL aislado opt-in")
    with IsolatedPostgres(dsn) as isolated:
        monkeypatch.setenv("DATABASE_URL", isolated.scoped_dsn)
        monkeypatch.delenv("POSTGRES_PASSWORD", raising=False)
        yield isolated


@pytest.fixture
def ids(sandbox):
    company, user, ticket = (str(uuid.uuid4()) for _ in range(3))
    with sandbox.connect() as conn:
        conn.execute(
            "INSERT INTO companies(id,name,name_normalized) VALUES (%s,%s,%s)",
            (company, "Empresa prueba", "empresa prueba"),
        )
        conn.execute(
            "INSERT INTO users(id,company_id,name,email,password_hash,role,status) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s)",
            (user, company, "Usuario", "user@example.test", "hash", "administrador", "active"),
        )
        conn.execute(
            "INSERT INTO tickets(id,company_id,requester_id,title,description) "
            "VALUES (%s,%s,%s,%s,%s)",
            (ticket, company, user, "Título", "Descripción"),
        )
    return ticket, user


def test_sql_log_persists_order_across_instances(sandbox, ids):
    ticket, actor = ids
    now = datetime(2025, 1, 1, tzinfo=timezone.utc)
    first = TicketModification(ticket, "priority", None, "Alta", actor, now)
    second = TicketModification(ticket, "status", "Abierto", "En progreso", actor, now)
    writer = InMemoryTicketModificationLog()
    writer.add(first)
    writer.add(second)
    assert InMemoryTicketModificationLog().list_by_ticket(ticket) == [first, second]
    assert writer._records == []


def test_external_connection_retains_rollback_control(sandbox, ids):
    ticket, actor = ids
    item = TicketModification(ticket, "priority", None, "Alta", actor, datetime.now(timezone.utc))
    with sandbox.connect() as conn:
        InMemoryTicketModificationLog().add(item, conn)
        assert InMemoryTicketModificationLog().list_by_ticket(ticket) == []
        conn.rollback()
    assert InMemoryTicketModificationLog().list_by_ticket(ticket) == []


def test_migration_is_repeatable(sandbox):
    with sandbox.connect() as conn:
        assert apply_migrations(conn) == []
        assert conn.execute("SELECT to_regclass('ticket_modifications') AS name").fetchone()["name"]


def test_upgrade_preserves_existing_ticket_without_inventing_history(monkeypatch):
    dsn = os.environ.get("HU26_TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("B.II.1 requiere PostgreSQL aislado opt-in")
    files = migration_runner.migration_files()
    monkeypatch.setattr(migration_runner, "migration_files", lambda: [
        path for path in files if path.name != "009_ticket_modifications.sql"
    ])
    with IsolatedPostgres(dsn) as isolated:
        company, user, ticket = (str(uuid.uuid4()) for _ in range(3))
        with isolated.connect() as conn:
            conn.execute(
                "INSERT INTO companies(id,name,name_normalized) VALUES (%s,%s,%s)",
                (company, "Empresa", "empresa"),
            )
            conn.execute(
                "INSERT INTO users(id,company_id,name,email,password_hash,role,status) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s)",
                (user, company, "Usuario", "legacy@example.test", "hash", "cliente", "active"),
            )
            conn.execute(
                "INSERT INTO tickets(id,company_id,requester_id,title,description,priority,status) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s)",
                (ticket, company, user, "Original", "Histórico", "Alta", "Cerrado"),
            )
            before = conn.execute("SELECT * FROM tickets WHERE id=%s", (ticket,)).fetchone()
        monkeypatch.setattr(migration_runner, "migration_files", lambda: files)
        with isolated.connect() as conn:
            assert apply_migrations(conn) == ["009_ticket_modifications.sql"]
            assert conn.execute("SELECT * FROM tickets WHERE id=%s", (ticket,)).fetchone() == before
            assert conn.execute("SELECT count(*) AS n FROM ticket_modifications").fetchone()["n"] == 0


def test_rejected_sql_write_does_not_publish_to_memory(sandbox, ids):
    ticket, actor = ids
    item = TicketModification(ticket, "invalid", None, "Alta", actor, datetime.now(timezone.utc))
    repository = InMemoryTicketModificationLog()
    with pytest.raises(psycopg.errors.CheckViolation):
        repository.add(item)
    assert repository._records == []
    assert repository.list_by_ticket(ticket) == []


def test_locked_ticket_is_fresh_and_excludes_concurrent_writer(sandbox, ids):
    ticket_id, _ = ids
    repository = InMemoryTicketRepository()
    with sandbox.connect() as first, sandbox.connect() as second:
        locked = repository.find_by_id_for_update(ticket_id, first)
        assert locked.id == ticket_id
        with pytest.raises(psycopg.errors.LockNotAvailable):
            second.execute("SELECT id FROM tickets WHERE id=%s FOR UPDATE NOWAIT", (ticket_id,))
        second.rollback()
        first.execute("UPDATE tickets SET priority='Alta' WHERE id=%s", (ticket_id,))
        first.commit()
        assert repository.find_by_id_for_update(ticket_id, second).priority == "Alta"


def test_locked_ticket_and_modification_rollback_together(sandbox, ids):
    ticket_id, actor = ids
    with sandbox.connect() as conn:
        ticket = InMemoryTicketRepository().find_by_id_for_update(ticket_id, conn)
        conn.execute("UPDATE tickets SET priority='Alta' WHERE id=%s", (ticket.id,))
        InMemoryTicketModificationLog().add(
            TicketModification(ticket.id, "priority", None, "Alta", actor, datetime.now(timezone.utc)),
            conn,
        )
        conn.rollback()
    assert InMemoryTicketRepository().find_by_id(ticket_id).priority is None
    assert InMemoryTicketModificationLog().list_by_ticket(ticket_id) == []


def test_coordinator_commits_ticket_and_log_together(sandbox, ids):
    from app.modules.tickets.infrastructure.ticket_transaction import ticket_transaction

    ticket_id, actor = ids
    with ticket_transaction(ticket_id) as (ticket, conn):
        conn.execute("UPDATE tickets SET priority='Alta' WHERE id=%s", (ticket.id,))
        InMemoryTicketModificationLog().add(
            TicketModification(ticket.id, "priority", None, "Alta", actor, datetime.now(timezone.utc)),
            conn,
        )
        assert InMemoryTicketRepository().find_by_id(ticket_id).priority is None
    assert InMemoryTicketRepository().find_by_id(ticket_id).priority == "Alta"
    assert len(InMemoryTicketModificationLog().list_by_ticket(ticket_id)) == 1


def test_coordinator_propagates_commit_failure_without_partial_write(sandbox, ids):
    from app.modules.tickets.infrastructure.ticket_transaction import ticket_transaction

    ticket_id, actor = ids
    with sandbox.connect() as conn:
        conn.execute("""CREATE FUNCTION reject_modification_commit() RETURNS trigger
            LANGUAGE plpgsql AS $$ BEGIN
              RAISE EXCEPTION 'commit rejected' USING ERRCODE='23514';
            END $$""")
        conn.execute("""CREATE CONSTRAINT TRIGGER reject_modification_commit
            AFTER INSERT ON ticket_modifications DEFERRABLE INITIALLY DEFERRED
            FOR EACH ROW EXECUTE FUNCTION reject_modification_commit()""")
    callbacks = []
    with pytest.raises(psycopg.errors.CheckViolation, match="commit rejected"):
        with ticket_transaction(ticket_id, after_commit=lambda: callbacks.append(True)) as (ticket, conn):
            conn.execute("UPDATE tickets SET priority='Alta' WHERE id=%s", (ticket.id,))
            InMemoryTicketModificationLog().add(
                TicketModification(ticket.id, "priority", None, "Alta", actor, datetime.now(timezone.utc)),
                conn,
            )
    assert InMemoryTicketRepository().find_by_id(ticket_id).priority is None
    assert InMemoryTicketModificationLog().list_by_ticket(ticket_id) == []
    assert callbacks == []


def test_external_coordinator_does_not_commit_caller_transaction(sandbox, ids):
    from app.modules.tickets.infrastructure.ticket_transaction import ticket_transaction

    ticket_id, _ = ids
    with sandbox.connect() as external:
        with ticket_transaction(ticket_id, conn=external) as (ticket, conn):
            conn.execute("UPDATE tickets SET priority='Alta' WHERE id=%s", (ticket.id,))
        assert InMemoryTicketRepository().find_by_id(ticket_id).priority is None
        external.rollback()
    assert InMemoryTicketRepository().find_by_id(ticket_id).priority is None


def test_coordinator_runs_callback_only_after_owned_commit(sandbox, ids):
    from app.modules.tickets.infrastructure.ticket_transaction import ticket_transaction

    ticket_id, _ = ids
    observed = []
    with ticket_transaction(
        ticket_id,
        after_commit=lambda: observed.append(InMemoryTicketRepository().find_by_id(ticket_id).priority),
    ) as (ticket, conn):
        conn.execute("UPDATE tickets SET priority='Alta' WHERE id=%s", (ticket.id,))
        assert observed == []
    assert observed == ["Alta"]


def test_external_coordinator_rejects_unmanaged_post_commit(sandbox, ids):
    from app.modules.tickets.infrastructure.ticket_transaction import ticket_transaction

    ticket_id, _ = ids
    with sandbox.connect() as external:
        with pytest.raises(ValueError, match="commit"):
            with ticket_transaction(ticket_id, conn=external, after_commit=lambda: None):
                pass


def test_priority_change_is_persisted_once_with_history(sandbox, ids):
    from app.modules.tickets.application.set_ticket_priority import set_persistent_ticket_priority

    ticket_id, actor = ids
    company = InMemoryTicketRepository().find_by_id(ticket_id).company_id
    kwargs = dict(ticket_id=ticket_id, actor_id=actor, actor_role="administrador",
                  actor_company_id=company, priority="Alta")
    assert set_persistent_ticket_priority(**kwargs).priority == "Alta"
    assert InMemoryTicketRepository().find_by_id(ticket_id).priority == "Alta"
    assert set_persistent_ticket_priority(**kwargs).priority == "Alta"
    assert len(InMemoryTicketModificationLog().list_by_ticket(ticket_id)) == 1


def test_priority_change_rechecks_tenant_under_lock(sandbox, ids):
    from app.modules.tickets.application.set_ticket_priority import set_persistent_ticket_priority
    from app.modules.tickets.application.get_ticket import TicketNotFoundError

    ticket_id, actor = ids
    with pytest.raises(TicketNotFoundError):
        set_persistent_ticket_priority(ticket_id=ticket_id, actor_id=actor,
            actor_role="administrador", actor_company_id=str(uuid.uuid4()), priority="Alta")
    assert InMemoryTicketRepository().find_by_id(ticket_id).priority is None
    assert InMemoryTicketModificationLog().list_by_ticket(ticket_id) == []


def test_priority_change_rollback_on_commit_failure(sandbox, ids):
    from app.modules.tickets.application.set_ticket_priority import set_persistent_ticket_priority

    ticket_id, actor = ids
    company = InMemoryTicketRepository().find_by_id(ticket_id).company_id
    with sandbox.connect() as conn:
        conn.execute("""CREATE FUNCTION reject_priority_commit() RETURNS trigger
            LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'priority rejected'
            USING ERRCODE='23514'; END $$""")
        conn.execute("""CREATE CONSTRAINT TRIGGER reject_priority_commit
            AFTER INSERT ON ticket_modifications DEFERRABLE INITIALLY DEFERRED
            FOR EACH ROW EXECUTE FUNCTION reject_priority_commit()""")
    with pytest.raises(psycopg.errors.CheckViolation):
        set_persistent_ticket_priority(ticket_id=ticket_id, actor_id=actor,
            actor_role="administrador", actor_company_id=company, priority="Alta")
    assert InMemoryTicketRepository().find_by_id(ticket_id).priority is None
    assert InMemoryTicketModificationLog().list_by_ticket(ticket_id) == []


def test_concurrent_same_priority_produces_one_change(sandbox, ids):
    from app.modules.tickets.application.set_ticket_priority import set_persistent_ticket_priority

    ticket_id, actor = ids
    company = InMemoryTicketRepository().find_by_id(ticket_id).company_id
    barrier = Barrier(2)

    def change():
        barrier.wait(timeout=10)
        return set_persistent_ticket_priority(
            ticket_id=ticket_id, actor_id=actor, actor_role="administrador",
            actor_company_id=company, priority="Alta",
        )

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(change) for _ in range(2)]
        assert [future.result(timeout=15).priority for future in futures] == ["Alta", "Alta"]
    assert len(InMemoryTicketModificationLog().list_by_ticket(ticket_id)) == 1


def test_status_lifecycle_survives_new_repository_and_reopens(sandbox, ids):
    from app.modules.tickets.application.update_ticket_status import set_persistent_ticket_status
    from app.modules.tickets.application.reopen_ticket import reopen_persistent_ticket

    ticket_id, actor = ids
    company = InMemoryTicketRepository().find_by_id(ticket_id).company_id
    with sandbox.connect() as conn:
        conn.execute("UPDATE tickets SET priority='Alta' WHERE id=%s", (ticket_id,))
    args = dict(ticket_id=ticket_id, actor_id=actor, actor_role="administrador",
                actor_company_id=company)
    set_persistent_ticket_status(**args, status="En progreso")
    resolved = set_persistent_ticket_status(**args, status="Resuelto")
    assert resolved.resolved_at is not None
    assert resolved.resolved_target_minutes == 240
    set_persistent_ticket_status(**args, status="Cerrado")
    assert InMemoryTicketRepository().find_by_id(ticket_id).resolved_at == resolved.resolved_at
    reopened = reopen_persistent_ticket(**args)
    assert reopened.status == "Abierto"
    assert InMemoryTicketRepository().find_by_id(ticket_id).resolved_at is None
    assert len(InMemoryTicketModificationLog().list_by_ticket(ticket_id)) == 4


@pytest.mark.parametrize("legacy_target", [None, 500])
def test_close_legacy_resolved_ticket_preserves_unknown_resolution(sandbox, ids, legacy_target):
    ticket_id, _ = ids
    clients = _real_http_sessions(sandbox, ids)
    with sandbox.connect() as conn:
        conn.execute(
            """UPDATE tickets SET status='Resuelto', priority='Alta',
               resolved_at=NULL, resolved_target_minutes=%s WHERE id=%s""",
            (legacy_target, ticket_id),
        )
    metrics_before = clients["admin"].get("/api/dashboard/support-metrics").json()
    response = clients["admin"].put(
        f"/api/tickets/{ticket_id}/status", json={"status": "Cerrado"}
    )
    assert response.status_code == 200, response.text
    ticket = InMemoryTicketRepository().find_by_id(ticket_id)
    assert ticket.resolved_at is None
    assert ticket.resolved_target_minutes == legacy_target
    metrics_after = clients["admin"].get("/api/dashboard/support-metrics").json()
    assert metrics_before["resolution_sample_size"] == metrics_after["resolution_sample_size"] == 0
    assert metrics_before["sla_sample_size"] == metrics_after["sla_sample_size"] == 0


def test_status_commit_failure_does_not_notify_or_write(sandbox, ids):
    from app.modules.tickets.application.update_ticket_status import set_persistent_ticket_status

    ticket_id, actor = ids
    company = InMemoryTicketRepository().find_by_id(ticket_id).company_id
    events = []
    with sandbox.connect() as conn:
        conn.execute("""CREATE FUNCTION reject_status_commit() RETURNS trigger
            LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'status rejected'
            USING ERRCODE='23514'; END $$""")
        conn.execute("""CREATE CONSTRAINT TRIGGER reject_status_commit
            AFTER INSERT ON ticket_modifications DEFERRABLE INITIALLY DEFERRED
            FOR EACH ROW EXECUTE FUNCTION reject_status_commit()""")
    with pytest.raises(psycopg.errors.CheckViolation):
        set_persistent_ticket_status(ticket_id=ticket_id, actor_id=actor,
            actor_role="administrador", actor_company_id=company, status="En progreso",
            notify=lambda **event: events.append(event))
    assert InMemoryTicketRepository().find_by_id(ticket_id).status == "Abierto"
    assert InMemoryTicketModificationLog().list_by_ticket(ticket_id) == []
    assert events == []


def test_status_noop_and_invalid_transition_have_no_effect(sandbox, ids):
    from app.modules.tickets.application.update_ticket_status import (
        InvalidStatusTransitionError, set_persistent_ticket_status,
    )

    ticket_id, actor = ids
    company = InMemoryTicketRepository().find_by_id(ticket_id).company_id
    args = dict(ticket_id=ticket_id, actor_id=actor, actor_role="administrador",
                actor_company_id=company)
    events = []
    set_persistent_ticket_status(**args, status="Abierto", notify=lambda **event: events.append(event))
    with pytest.raises(InvalidStatusTransitionError):
        set_persistent_ticket_status(**args, status="Cerrado")
    assert InMemoryTicketRepository().find_by_id(ticket_id).status == "Abierto"
    assert InMemoryTicketModificationLog().list_by_ticket(ticket_id) == []
    assert events == []


def test_http_priority_and_lifecycle_persist_across_repositories(sandbox, ids):
    from fastapi.testclient import TestClient
    from app.main import app
    from app.modules.identity.interface.dependencies import get_current_user

    ticket_id, actor = ids
    company = InMemoryTicketRepository().find_by_id(ticket_id).company_id
    app.dependency_overrides[get_current_user] = lambda: {
        "id": actor, "role": "administrador", "company_id": company,
    }
    try:
        api = TestClient(app)
        assert api.put(f"/api/tickets/{ticket_id}/priority", json={"priority": "Alta"}).status_code == 200
        assert InMemoryTicketRepository().find_by_id(ticket_id).priority == "Alta"
        for status in ("En progreso", "Resuelto", "Cerrado"):
            response = api.put(f"/api/tickets/{ticket_id}/status", json={"status": status})
            assert response.status_code == 200, response.text
            assert InMemoryTicketRepository().find_by_id(ticket_id).status == status
        assert api.post(f"/api/tickets/{ticket_id}/reopen").status_code == 200
        assert InMemoryTicketRepository().find_by_id(ticket_id).status == "Abierto"
        assert len(InMemoryTicketModificationLog().list_by_ticket(ticket_id)) == 5
    finally:
        app.dependency_overrides.pop(get_current_user, None)


def _real_http_sessions(sandbox, ids):
    from fastapi.testclient import TestClient
    from app.main import app
    from app.modules.identity.infrastructure.password_hasher import Argon2PasswordHasher

    ticket_id, admin_id = ids
    company = InMemoryTicketRepository().find_by_id(ticket_id).company_id
    technician, client, other_company, outsider = (str(uuid.uuid4()) for _ in range(4))
    password_hash = Argon2PasswordHasher().hash("TestingPassword123")
    with sandbox.connect() as conn:
        conn.execute("UPDATE users SET email=%s,password_hash=%s WHERE id=%s",
                     ("admin@example.com", password_hash, admin_id))
        conn.execute("INSERT INTO companies(id,name,name_normalized) VALUES (%s,%s,%s)",
                     (other_company, "Otra empresa", "otra empresa"))
        for user_id, tenant, email, role in (
            (technician, company, "tech@example.com", "tecnico"),
            (client, company, "client@example.com", "cliente"),
            (outsider, other_company, "other@example.com", "administrador"),
        ):
            conn.execute(
                "INSERT INTO users(id,company_id,name,email,password_hash,role,status) "
                "VALUES (%s,%s,%s,%s,%s,%s,'active')",
                (user_id, tenant, "Usuario", email, password_hash, role),
            )
        conn.execute("UPDATE tickets SET assignee_id=%s WHERE id=%s", (technician, ticket_id))
    clients = {}
    for label, email in (("admin", "admin@example.com"), ("tech", "tech@example.com"),
                         ("client", "client@example.com"), ("outsider", "other@example.com")):
        api = TestClient(app, raise_server_exceptions=False)
        login = api.post("/api/auth/login", json={"email": email, "password": "TestingPassword123"})
        assert login.status_code == 200, login.text
        clients[label] = api
    return clients


def test_real_sessions_enforce_roles_and_tenant_for_mutations(sandbox, ids):
    ticket_id, _ = ids
    clients = _real_http_sessions(sandbox, ids)
    path = f"/api/tickets/{ticket_id}"
    assert clients["client"].put(path + "/priority", json={"priority": "Alta"}).status_code == 404
    assert clients["outsider"].put(path + "/priority", json={"priority": "Alta"}).status_code == 404
    assert clients["tech"].post(path + "/reopen").status_code == 404
    assert clients["tech"].put(path + "/priority", json={"priority": "Alta"}).status_code == 200
    assert clients["admin"].put(path + "/status", json={"status": "En progreso"}).status_code == 200
    assert InMemoryTicketRepository().find_by_id(ticket_id).status == "En progreso"


def test_concurrent_real_http_updates_record_only_one_effective_change(sandbox, ids):
    ticket_id, _ = ids
    clients = _real_http_sessions(sandbox, ids)
    barrier = Barrier(2)

    def update(label):
        barrier.wait(timeout=10)
        return clients[label].put(f"/api/tickets/{ticket_id}/priority", json={"priority": "Alta"})

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(update, ("admin", "tech")))
    assert [result.status_code for result in results] == [200, 200]
    assert len(InMemoryTicketModificationLog().list_by_ticket(ticket_id)) == 1


def test_real_http_failed_commit_does_not_persist(sandbox, ids):
    from app.modules.tickets.infrastructure.notification_repository import get_notification_repository

    ticket_id, _ = ids
    clients = _real_http_sessions(sandbox, ids)
    notifications_before = get_notification_repository().count()
    with sandbox.connect() as conn:
        conn.execute("""CREATE FUNCTION reject_http_commit() RETURNS trigger
            LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'commit failure'
            USING ERRCODE='23514'; END $$""")
        conn.execute("""CREATE CONSTRAINT TRIGGER reject_http_commit
            AFTER INSERT ON ticket_modifications DEFERRABLE INITIALLY DEFERRED
            FOR EACH ROW EXECUTE FUNCTION reject_http_commit()""")
    response = clients["admin"].put(f"/api/tickets/{ticket_id}/status", json={"status": "En progreso"})
    assert response.status_code == 500
    assert InMemoryTicketRepository().find_by_id(ticket_id).status == "Abierto"
    assert InMemoryTicketModificationLog().list_by_ticket(ticket_id) == []
    assert get_notification_repository().count() == notifications_before
