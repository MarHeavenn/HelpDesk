"""Tenant de demostracion para despliegues con PostgreSQL (HU-26).

La semilla historica de `dev_server` crea cuentas sin empresa, validas solo
en el repositorio en memoria. En PostgreSQL `tickets.company_id` es
obligatorio y una cuenta sin empresa no puede operar, de modo que un
despliegue recien creado quedaria vacio.

Este modulo crea un tenant completo e idempotente:

- una empresa demo,
- cuatro cuentas: administrador de plataforma (sin empresa),
  administrador de la empresa, tecnico y cliente,
- tickets de ejemplo con sus estados de SLA.

Solo se ejecuta cuando `HELPDESK_SEED_DEMO=1`. Es una semilla de
demostracion: no debe activarse en un entorno con datos reales.
"""

from __future__ import annotations

import os
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from app.infrastructure.db import postgres_configured
from app.modules.companies.domain.entities import Company
from app.modules.companies.domain.validators import normalize_company_name
from app.modules.companies.infrastructure.company_repository import (
    InMemoryCompanyRepository,
    get_company_repository,
)
from app.modules.identity.domain.entities import User, normalize_email
from app.modules.identity.infrastructure.password_hasher import Argon2PasswordHasher
from app.modules.identity.infrastructure.user_repository import (
    InMemoryUserRepository,
    get_user_repository,
)
from app.modules.sla.application.policies import target_minutes_for
from app.modules.tickets.domain.entities import (
    IN_PROGRESS_STATUS,
    OPEN_STATUS,
    RESOLVED_STATUS,
    AssignmentRecord,
    Ticket,
)
from app.modules.tickets.infrastructure.assignment_log import (
    InMemoryAssignmentLog,
    get_assignment_log,
)
from app.modules.tickets.infrastructure.ticket_repository import (
    InMemoryTicketRepository,
    get_ticket_repository,
)

DEMO_COMPANY_NAME = "Clínica Demo"
DEMO_COMPANY_EMAIL = "contacto@clinica-demo.dev"
DEMO_COMPANY_PHONE = "+57 300 000 0000"
DEMO_COMPANY_CONTACT = "Ana Torres"

DEFAULT_PLATFORM_EMAIL = "plataforma@helpdesk.dev"
DEFAULT_ADMIN_EMAIL = "admin@helpdesk.dev"
DEFAULT_TECH_EMAIL = "tecnico@helpdesk.dev"
DEFAULT_CLIENT_EMAIL = "cliente@helpdesk.dev"

# Tickets de demostracion de HU-16. Las edades se expresan en minutos
# respecto del arranque y se calculan con los objetivos vigentes de SLA:
# uno queda en riesgo, otro incumplido, otro en tiempo y otro resuelto.
SLA_DEMO_TICKETS = (
    {
        "title": "Correo corporativo no sincroniza",
        "description": "El correo dejo de actualizarse esta manana.",
        "priority": "Crítica",
        "age_minutes": 110,
        "status": OPEN_STATUS,
        "assigned": True,
        "resolved_minutes_ago": None,
    },
    {
        "title": "Factura de octubre no se genera",
        "description": "El modulo de facturacion devuelve un error al cerrar.",
        "priority": "Alta",
        "age_minutes": 255,
        "status": IN_PROGRESS_STATUS,
        "assigned": True,
        "resolved_minutes_ago": None,
    },
    {
        "title": "Solicitud de acceso a reportes",
        "description": "Necesito permisos de solo lectura para el tablero.",
        "priority": "Media",
        "age_minutes": 30,
        "status": IN_PROGRESS_STATUS,
        "assigned": True,
        "resolved_minutes_ago": None,
    },
    {
        "title": "Impresora del piso 3 sin conexion",
        "description": "La impresora no responde desde ayer.",
        "priority": "Crítica",
        "age_minutes": 60,
        "status": RESOLVED_STATUS,
        "assigned": False,
        "resolved_minutes_ago": 10,
    },
)


class DemoSeedError(RuntimeError):
    """La semilla no puede aplicarse sin pisar datos existentes."""


@dataclass(frozen=True)
class DemoAccount:
    """Cuenta demo con su rol y su contrasena en claro de origen."""

    name: str
    email: str
    password: str
    role: str


@dataclass(frozen=True)
class DemoTenantSpec:
    """Datos de la empresa y sus cuentas de demostracion."""

    company_name: str
    company_email: str
    company_contact: str
    company_phone: str
    platform_admin: DemoAccount
    administrator: DemoAccount
    technician: DemoAccount
    client: DemoAccount


@dataclass(frozen=True)
class DemoSeedResult:
    """Agregados creados o reutilizados por la semilla."""

    company: Company
    platform_admin: User
    administrator: User
    technician: User
    client: User
    tickets: list[Ticket]


def demo_seed_enabled() -> bool:
    """La semilla de despliegue exige una activacion explicita."""
    return os.getenv("HELPDESK_SEED_DEMO") == "1"


def ensure_demo_company(
    companies: InMemoryCompanyRepository,
    spec: DemoTenantSpec,
) -> Company:
    """Crea la empresa demo una sola vez, bajo el bloqueo de nombre."""
    normalized = normalize_company_name(spec.company_name)
    with companies.name_lock(normalized) as conn:
        existing = companies.find_by_name_normalized(normalized, conn)
        if existing is not None:
            return existing
        company = Company(
            id=str(uuid.uuid4()),
            name=spec.company_name.strip(),
            name_normalized=normalized,
            email=spec.company_email,
            phone=spec.company_phone,
            contact_name=spec.company_contact,
            status="active",
            created_at=datetime.now(timezone.utc),
        )
        companies.add(company, conn=conn)
    return company


def ensure_demo_account(
    users: InMemoryUserRepository,
    account: DemoAccount,
    company_id: str | None,
) -> User:
    """Crea la cuenta o la reutiliza sin cambiar rol ni contrasena."""
    existing = users.find_by_email(account.email)
    if existing is not None:
        if existing.role != account.role:
            raise DemoSeedError(
                f"{account.email} ya existe con rol {existing.role!r}; "
                f"se esperaba {account.role!r}"
            )
        if existing.company_id == company_id:
            return existing
        if existing.company_id is not None:
            # Reasignar una cuenta con tickets rompe las claves foraneas
            # compuestas (company_id, id) de tickets. Es preferible detener
            # la semilla que dejar datos inconsistentes.
            raise DemoSeedError(
                f"{account.email} ya pertenece a otra empresa; "
                "no se reasigna una cuenta con actividad"
            )
        # Una cuenta heredada sin empresa puede adoptar el tenant demo:
        # aun no tiene tickets que dependan de ella.
        existing.company_id = company_id
        if postgres_configured():
            users.add(existing)
        return existing

    user = User(
        id=str(uuid.uuid4()),
        name=account.name.strip(),
        email=normalize_email(account.email),
        password_hash=Argon2PasswordHasher().hash(account.password),
        role=account.role,
        company_id=company_id,
    )
    users.add(user)
    return user


def seed_demo_tickets(
    *,
    company_id: str | None,
    requester_id: str,
    administrator_id: str,
    technician_id: str,
    technician_name: str,
    tickets: InMemoryTicketRepository,
    assignments: InMemoryAssignmentLog | None = None,
    now: datetime | None = None,
) -> list[Ticket]:
    """Siembra tickets del tenant de forma idempotente.

    Repite el alta solo si falta un ticket con el mismo titulo para el
    mismo solicitante. Los tickets asignados dejan su registro de
    asignacion para que el detalle y el historial sean coherentes.
    """
    reference = now if now is not None else datetime.now(timezone.utc)
    existing_titles = {
        ticket.title for ticket in tickets.list_by_requester(requester_id)
    }
    created: list[Ticket] = []

    for spec in SLA_DEMO_TICKETS:
        if spec["title"] in existing_titles:
            continue
        created_at = reference - timedelta(minutes=spec["age_minutes"])
        resolved_minutes_ago = spec["resolved_minutes_ago"]
        resolved_at = (
            reference - timedelta(minutes=resolved_minutes_ago)
            if resolved_minutes_ago is not None
            else None
        )
        assigned = bool(spec["assigned"])
        ticket = Ticket(
            id=str(uuid.uuid4()),
            title=spec["title"],
            description=spec["description"],
            requester_id=requester_id,
            created_at=created_at,
            priority=spec["priority"],
            status=spec["status"],
            assignee_id=technician_id if assigned else None,
            assignee_name=technician_name if assigned else None,
            resolved_at=resolved_at,
            resolved_target_minutes=(
                target_minutes_for(spec["priority"])
                if resolved_at is not None
                else None
            ),
            company_id=company_id,
        )
        tickets.add(ticket)
        if assigned and assignments is not None:
            assignments.add(
                AssignmentRecord(
                    ticket_id=ticket.id,
                    previous_assignee_id=None,
                    new_assignee_id=technician_id,
                    actor_id=administrator_id,
                    assigned_at=created_at + timedelta(minutes=1),
                )
            )
        created.append(ticket)
    return created


def seed_demo_tenant(
    spec: DemoTenantSpec,
    *,
    users: InMemoryUserRepository | None = None,
    companies: InMemoryCompanyRepository | None = None,
    tickets: InMemoryTicketRepository | None = None,
    assignments: InMemoryAssignmentLog | None = None,
    now: datetime | None = None,
) -> DemoSeedResult:
    """Crea empresa, cuentas y tickets demo de forma idempotente."""
    users = users if users is not None else get_user_repository()
    companies = companies if companies is not None else get_company_repository()
    tickets = tickets if tickets is not None else get_ticket_repository()
    assignments = (
        assignments if assignments is not None else get_assignment_log()
    )

    company = ensure_demo_company(companies, spec)
    platform_admin = ensure_demo_account(users, spec.platform_admin, None)
    administrator = ensure_demo_account(users, spec.administrator, company.id)
    technician = ensure_demo_account(users, spec.technician, company.id)
    client = ensure_demo_account(users, spec.client, company.id)
    created = seed_demo_tickets(
        company_id=company.id,
        requester_id=client.id,
        administrator_id=administrator.id,
        technician_id=technician.id,
        technician_name=technician.name,
        tickets=tickets,
        assignments=assignments,
        now=now,
    )
    return DemoSeedResult(
        company=company,
        platform_admin=platform_admin,
        administrator=administrator,
        technician=technician,
        client=client,
        tickets=created,
    )
