"""Prepara cuentas demo SQL sin cambiar cuentas incompatibles existentes."""

from dataclasses import dataclass
from uuid import NAMESPACE_URL, uuid4, uuid5

from app.infrastructure.db import postgres_configured
from app.modules.companies.domain.entities import Company
from app.modules.companies.domain.validators import normalize_company_name
from app.modules.companies.infrastructure.company_repository import InMemoryCompanyRepository
from app.modules.identity.domain.entities import User, validate_password
from app.modules.identity.infrastructure.password_hasher import Argon2PasswordHasher
from app.modules.identity.infrastructure.user_repository import InMemoryUserRepository


class DemoSeedConflict(RuntimeError):
    """La semilla no puede continuar sin alterar datos incompatibles."""


@dataclass(frozen=True)
class DemoIdentity:
    company_id: str


COMPANY_NAME = "Empresa Demo HelpDesk"
COMPANY_ID = str(uuid5(NAMESPACE_URL, "helpdesk:demo:company:v1"))
ACCOUNTS = (
    ("admin@helpdesk.dev", "Administrador Plataforma", "administrador", "DEV_ADMIN_PASSWORD", False),
    ("admin.empresa@helpdesk.dev", "Administrador Empresa", "administrador", "DEV_COMPANY_ADMIN_PASSWORD", True),
    ("tecnico@helpdesk.dev", "Técnico Demo", "tecnico", "DEV_TECH_PASSWORD", True),
    ("cliente@helpdesk.dev", "Cliente Demo", "cliente", "DEV_CLIENT_PASSWORD", True),
)


def seed_demo_identity(environment) -> DemoIdentity:
    """Crea o reutiliza cuentas compatibles dentro de una transacción SQL."""
    if not postgres_configured():
        raise RuntimeError("La semilla demo requiere PostgreSQL")
    companies = InMemoryCompanyRepository()
    users = InMemoryUserRepository()
    normalized = normalize_company_name(COMPANY_NAME)
    hasher = Argon2PasswordHasher()
    with companies.name_lock(normalized) as conn:
        company = companies.find_by_name_normalized(normalized, conn)
        if company is not None and company.id != COMPANY_ID:
            raise DemoSeedConflict("el nombre de empresa demo ya está ocupado")
        if company is None:
            existing_id = companies.find_by_id(COMPANY_ID)
            if existing_id is not None:
                raise DemoSeedConflict("el identificador de empresa demo ya está ocupado")
            company = Company(
                id=COMPANY_ID, name=COMPANY_NAME, name_normalized=normalized,
                email="empresa@helpdesk.dev",
            )
            companies.add(company, conn)
        if company.status != "active":
            raise DemoSeedConflict("la empresa demo no está activa")

        for email, name, role, password_key, belongs in ACCOUNTS:
            existing = users.find_by_email(email)
            expected_company = COMPANY_ID if belongs else None
            if existing is not None:
                with users.locked_account(existing.id, conn):
                    existing = users.load_persistent_for_update(existing.id, conn)
                    if (existing is None or existing.role != role
                            or existing.company_id not in (None, expected_company)):
                        raise DemoSeedConflict(f"cuenta demo incompatible: {email}")
                    if not belongs and existing.company_id is not None:
                        raise DemoSeedConflict(f"cuenta demo incompatible: {email}")
                    if belongs and existing.company_id is None:
                        existing.company_id = COMPANY_ID
                        users.sync_persistent(existing, conn)
                continue
            password = validate_password(environment.get(password_key))
            users.add(User(
                id=str(uuid4()), name=name, email=email,
                password_hash=hasher.hash(password), role=role,
                company_id=expected_company,
            ), conn)
    return DemoIdentity(company_id=COMPANY_ID)
