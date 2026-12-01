"""Tenant de demostracion para despliegues (HU-26).

Verifica que la semilla crea empresa, cuentas y tickets coherentes, y que
repetirla no duplica datos ni cambia credenciales existentes.
"""

import os
import sys
from datetime import datetime, timezone

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.demo_seed import (
    DemoAccount,
    DemoSeedError,
    DemoTenantSpec,
    demo_seed_enabled,
    seed_demo_tenant,
)
from app.modules.companies.infrastructure.company_repository import (
    InMemoryCompanyRepository,
)
from app.modules.identity.infrastructure.user_repository import (
    InMemoryUserRepository,
)
from app.modules.tickets.infrastructure.assignment_log import (
    InMemoryAssignmentLog,
)
from app.modules.tickets.infrastructure.ticket_repository import (
    InMemoryTicketRepository,
)


def _spec() -> DemoTenantSpec:
    return DemoTenantSpec(
        company_name="Clinica Demo",
        company_email="contacto@clinica-demo.dev",
        company_contact="Ana Torres",
        company_phone="+57 300 000 0000",
        platform_admin=DemoAccount(
            name="Plataforma",
            email="plataforma@helpdesk.dev",
            password="Demo12345",
            role="administrador",
        ),
        administrator=DemoAccount(
            name="Administrador",
            email="admin@helpdesk.dev",
            password="Demo12345",
            role="administrador",
        ),
        technician=DemoAccount(
            name="Tecnico",
            email="tecnico@helpdesk.dev",
            password="Demo12345",
            role="tecnico",
        ),
        client=DemoAccount(
            name="Cliente",
            email="cliente@helpdesk.dev",
            password="Demo12345",
            role="cliente",
        ),
    )


def _repositories():
    return (
        InMemoryUserRepository(),
        InMemoryCompanyRepository(),
        InMemoryTicketRepository(),
        InMemoryAssignmentLog(),
    )


def test_seed_is_disabled_by_default(monkeypatch):
    monkeypatch.delenv("HELPDESK_SEED_DEMO", raising=False)
    assert demo_seed_enabled() is False
    monkeypatch.setenv("HELPDESK_SEED_DEMO", "1")
    assert demo_seed_enabled() is True


def test_seed_creates_a_complete_tenant():
    users, companies, tickets, assignments = _repositories()
    users_repo = users
    result = seed_demo_tenant(
        _spec(),
        users=users_repo,
        companies=companies,
        tickets=tickets,
        assignments=assignments,
        now=datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc),
    )

    assert result.company.name == "Clinica Demo"
    assert result.platform_admin.company_id is None
    assert result.administrator.company_id == result.company.id
    assert result.technician.company_id == result.company.id
    assert result.client.company_id == result.company.id

    assert len(result.tickets) == 4
    assert all(t.company_id == result.company.id for t in result.tickets)
    assert all(t.requester_id == result.client.id for t in result.tickets)
    assert len(assignments.list_by_ticket(result.tickets[0].id)) == 1


def test_seed_is_idempotent_and_keeps_existing_credentials():
    users, companies, tickets, assignments = _repositories()
    spec = _spec()
    first = seed_demo_tenant(
        spec,
        users=users,
        companies=companies,
        tickets=tickets,
        assignments=assignments,
    )
    password_hash = first.administrator.password_hash

    second = seed_demo_tenant(
        spec,
        users=users,
        companies=companies,
        tickets=tickets,
        assignments=assignments,
    )

    assert second.company.id == first.company.id
    assert second.administrator.id == first.administrator.id
    assert second.administrator.password_hash == password_hash
    assert len(tickets.list_by_requester(first.client.id)) == 4
    assert len(companies.list_all()) == 1


def test_seed_rejects_an_email_owned_by_another_role():
    users, companies, tickets, assignments = _repositories()
    spec = _spec()
    seed_demo_tenant(
        spec,
        users=users,
        companies=companies,
        tickets=tickets,
        assignments=assignments,
    )

    conflicting = DemoTenantSpec(
        company_name=spec.company_name,
        company_email=spec.company_email,
        company_contact=spec.company_contact,
        company_phone=spec.company_phone,
        platform_admin=spec.platform_admin,
        administrator=DemoAccount(
            name="Otro",
            email=spec.technician.email,
            password="Demo12345",
            role="administrador",
        ),
        technician=spec.technician,
        client=spec.client,
    )

    with pytest.raises(DemoSeedError):
        seed_demo_tenant(
            conflicting,
            users=users,
            companies=companies,
            tickets=tickets,
            assignments=assignments,
        )
