"""D.3: la semilla demo es explícita y preserva los datos."""

import pytest

from test_hu26_ticket_modification_sql import sandbox  # noqa: F401
from test_hu26_demo_identity_sql import _environment
from app.modules.identity.infrastructure.user_repository import InMemoryUserRepository
from app.modules.tickets.infrastructure.ticket_repository import InMemoryTicketRepository


def test_normal_startup_never_runs_demo(monkeypatch):
    from scripts import start_server
    monkeypatch.setattr(start_server, "prepare_demo", lambda *_: pytest.fail("seed ejecutada"))
    start_server.prepare_if_enabled({})
    start_server.prepare_if_enabled({"HELPDESK_DEMO": "0"})


def test_invalid_demo_mode_fails_explicitly():
    from scripts.start_server import prepare_if_enabled
    with pytest.raises(ValueError):
        prepare_if_enabled({"HELPDESK_DEMO": "true"})


def test_demo_startup_is_repeatable_in_sql(sandbox):
    from scripts.start_server import prepare_if_enabled
    env = dict(_environment(), HELPDESK_DEMO="1")
    prepare_if_enabled(env)
    user = InMemoryUserRepository().find_by_email("cliente@helpdesk.dev")
    tickets = InMemoryTicketRepository().list_by_requester(user.id)
    assert len(tickets) == 4
    assert all(ticket.company_id == user.company_id for ticket in tickets)
    prepare_if_enabled(env)
    assert len(InMemoryTicketRepository().list_by_requester(user.id)) == 4
