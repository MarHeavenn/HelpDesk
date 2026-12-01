"""D.1: identidades demo sin modificar datos ajenos."""

import pytest

from test_hu26_ticket_modification_sql import sandbox  # noqa: F401
from app.modules.identity.infrastructure.user_repository import InMemoryUserRepository


def _environment():
    return {
        "DEV_ADMIN_PASSWORD": "test-admin-123",
        "DEV_COMPANY_ADMIN_PASSWORD": "test-company-admin-123",
        "DEV_TECH_PASSWORD": "test-tech-123",
        "DEV_CLIENT_PASSWORD": "test-client-123",
    }


def test_demo_identity_is_multitenant_and_repeatable(sandbox):
    from scripts.seed_demo_identity import seed_demo_identity

    first = seed_demo_identity(_environment())
    users = InMemoryUserRepository()
    expected = {
        "admin@helpdesk.dev": (None, "administrador"),
        "admin.empresa@helpdesk.dev": (first.company_id, "administrador"),
        "tecnico@helpdesk.dev": (first.company_id, "tecnico"),
        "cliente@helpdesk.dev": (first.company_id, "cliente"),
    }
    before = {}
    for email, (company, role) in expected.items():
        user = users.find_by_email(email)
        assert (user.company_id, user.role, user.status) == (company, role, "active")
        before[email] = (user.id, user.password_hash, user.created_at)
    changed_passwords = {name: "different-password" for name in _environment()}
    second = seed_demo_identity(changed_passwords)
    assert second.company_id == first.company_id
    for email in expected:
        user = InMemoryUserRepository().find_by_email(email)
        assert (user.id, user.password_hash, user.created_at) == before[email]


def test_conflicting_existing_account_is_not_changed(sandbox):
    from scripts.seed_demo_identity import DemoSeedConflict, seed_demo_identity
    from app.modules.identity.application.provision import provision_user

    users = InMemoryUserRepository()
    existing = provision_user("Usuario ajeno", "tecnico@helpdesk.dev", "strong-password",
                              "administrador", users)
    original = users.find_by_id(existing.id)
    with pytest.raises(DemoSeedConflict):
        seed_demo_identity(_environment())
    after = users.find_by_id(existing.id)
    assert after == original


def test_existing_unassociated_demo_user_keeps_credentials_and_disabled_status(sandbox):
    from scripts.seed_demo_identity import seed_demo_identity
    from app.modules.identity.application.provision import provision_user

    users = InMemoryUserRepository()
    existing = provision_user("Técnico anterior", "tecnico@helpdesk.dev", "strong-password",
                              "tecnico", users)
    existing.status = "deactivated"
    users.sync_persistent(existing)
    result = seed_demo_identity(_environment())
    after = users.find_by_id(existing.id)
    assert after.company_id == result.company_id
    assert after.status == "deactivated"
    assert after.password_hash == existing.password_hash
    assert after.name == existing.name


def test_company_name_collision_does_not_take_over_existing_company(sandbox):
    from scripts.seed_demo_identity import DemoSeedConflict, seed_demo_identity
    from app.modules.companies.application.company_lifecycle import create_company
    from app.modules.companies.infrastructure.company_repository import InMemoryCompanyRepository

    company, _ = create_company(name="Empresa Demo HelpDesk", email="ajena@example.com")
    with pytest.raises(DemoSeedConflict):
        seed_demo_identity(_environment())
    assert InMemoryCompanyRepository().find_by_id(company.id).email == "ajena@example.com"
    assert InMemoryUserRepository().find_by_email("admin@helpdesk.dev") is None


def test_missing_password_rolls_back_company_and_all_accounts(sandbox):
    from scripts.seed_demo_identity import COMPANY_ID, seed_demo_identity
    from app.modules.companies.infrastructure.company_repository import InMemoryCompanyRepository

    env = _environment()
    del env["DEV_CLIENT_PASSWORD"]
    with pytest.raises(ValueError):
        seed_demo_identity(env)
    assert InMemoryCompanyRepository().find_by_id(COMPANY_ID) is None
    assert InMemoryUserRepository().find_by_email("admin@helpdesk.dev") is None
