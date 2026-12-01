"""Arranque local del backend con datos de demostracion.

Solo para desarrollo. Crea un administrador y un tecnico en el
repositorio en memoria (no existe endpoint publico para esos roles) y
levanta la API en localhost. Los datos se pierden al detener el proceso.

Uso (desde backend/):
    ..\\.venv\\Scripts\\python.exe dev_server.py

Variables de entorno opcionales:
    HOST, PORT
    DEV_ADMIN_NAME, DEV_ADMIN_EMAIL, DEV_ADMIN_PASSWORD
    DEV_TECH_NAME, DEV_TECH_EMAIL, DEV_TECH_PASSWORD

Si no se define una contrasena, se genera una aleatoria y se muestra en
la consola. No se guardan credenciales en el repositorio.
"""

import os
import secrets
from datetime import datetime

# El arranque local usa repositorios en memoria salvo que se configure una
# base de datos. El seam evita exigir PostgreSQL para la demostracion.
os.environ.setdefault("HELPDESK_ALLOW_IN_MEMORY", "1")

import uvicorn

from app.main import app, initialize_database
from app.modules.identity.application.provision import provision_user
from app.modules.identity.application.register import (
    EmailAlreadyExistsError,
    RegistrationValidationError,
    register_user,
)
from app.modules.identity.domain.entities import User
from app.modules.identity.infrastructure.password_hasher import Argon2PasswordHasher
from app.modules.identity.infrastructure.user_repository import (
    InMemoryUserRepository,
    get_user_repository,
)
from app.modules.tickets.domain.entities import Ticket
from app.modules.tickets.infrastructure.assignment_log import (
    InMemoryAssignmentLog,
    get_assignment_log,
)
from app.modules.tickets.infrastructure.ticket_repository import (
    InMemoryTicketRepository,
    get_ticket_repository,
)
from app.demo_seed import (
    DEFAULT_ADMIN_EMAIL,
    DEFAULT_CLIENT_EMAIL,
    DEFAULT_PLATFORM_EMAIL,
    DEFAULT_TECH_EMAIL,
    DEMO_COMPANY_CONTACT,
    DEMO_COMPANY_EMAIL,
    DEMO_COMPANY_NAME,
    DEMO_COMPANY_PHONE,
    SLA_DEMO_TICKETS,
    DemoAccount,
    DemoSeedError,
    DemoTenantSpec,
    demo_seed_enabled,
    seed_demo_tenant,
    seed_demo_tickets,
)
from app.infrastructure.db import postgres_configured


def _resolve_password(env_name: str) -> tuple[str, bool]:
    """Devuelve la contrasena configurada o una generada y si fue generada."""
    configured = os.getenv(env_name)
    if configured:
        return configured, False
    return secrets.token_urlsafe(12), True


def should_seed_demo_tickets() -> bool:
    """Los tickets demo solo existen en el modo en memoria (RF-168).

    En Compose hay PostgreSQL y `tickets.company_id` es obligatorio, mientras
    que las credenciales demo no tienen empresa: intentar sembrarlos detiene
    el arranque de la API antes de poder servir `/health`.
    """
    return not (os.getenv("DATABASE_URL") or os.getenv("POSTGRES_PASSWORD"))


def seed_demo_users(
    users: InMemoryUserRepository,
    *,
    admin_name: str,
    admin_email: str,
    admin_password: str,
    tech_name: str,
    tech_email: str,
    tech_password: str,
) -> dict[str, User]:
    """Crea el administrador y el tecnico si sus correos no existen."""
    demo_users = (
        (admin_name, admin_email, admin_password, "administrador"),
        (tech_name, tech_email, tech_password, "tecnico"),
    )
    seeded: dict[str, User] = {}
    for name, email, password, role in demo_users:
        existing = _find_demo_user(users, email, role)
        if existing is not None:
            seeded[role] = existing
            continue
        seeded[role] = provision_user(
            name=name,
            email=email,
            password=password,
            role=role,
            users=users,
        )
    return seeded


def _find_demo_user(users: InMemoryUserRepository, email: str, role: str) -> User | None:
    """Recupera la cuenta local o persistida sin cambiar sus credenciales."""
    existing = users.find_by_email(email)
    if existing is None:
        existing = users.find_by_email_persistent(email)
        if existing is not None:
            if existing.role != role or existing.company_id is not None:
                raise RegistrationValidationError("demo email belongs to an incompatible account")
            existing = users.cache_persistent_user(existing)
    if existing is not None and (existing.role != role or existing.company_id is not None):
        raise RegistrationValidationError("demo email belongs to an incompatible account")
    return existing


def seed_sla_demo_client(
    users: InMemoryUserRepository,
    *,
    name: str,
    email: str,
    password: str,
) -> User:
    """Crea el cliente de demostracion si no existe (idempotente)."""
    existing = _find_demo_user(users, email, "cliente")
    if existing is not None:
        return existing
    return register_user(
        name=name,
        email=email,
        password=password,
        role="cliente",
        users=users,
    )


def seed_sla_demo_tickets(
    *,
    requester_id: str,
    administrator_id: str,
    technician_id: str,
    technician_name: str,
    tickets: InMemoryTicketRepository,
    assignments: InMemoryAssignmentLog | None = None,
    now: datetime | None = None,
) -> list[Ticket]:
    """Siembra tickets de HU-16 con antiguedades calculadas (idempotente).

    Delega en la semilla compartida para que el modo en memoria y el
    despliegue con PostgreSQL creen exactamente los mismos tickets.
    """
    return seed_demo_tickets(
        company_id=None,
        requester_id=requester_id,
        administrator_id=administrator_id,
        technician_id=technician_id,
        technician_name=technician_name,
        tickets=tickets,
        assignments=assignments,
        now=now,
    )


def _print_credentials(
    role: str,
    email: str,
    password: str,
    generated: bool,
    env_name: str,
    user: User,
) -> None:
    """Muestra el acceso de desarrollo sin ocultar la contrasena generada."""
    if not user.password_hash or not Argon2PasswordHasher().verify(user.password_hash, password):
        print(f"  {role}: {email} / (cuenta existente; conserva su contrasena anterior)")
    elif generated:
        print(f"  {role}: {email} / {password}")
    else:
        print(f"  {role}: {email} / (contrasena de {env_name})")


def main() -> None:
    """Siembra los datos de demostracion y arranca uvicorn."""
    admin_name = os.getenv("DEV_ADMIN_NAME", "Administrador Local")
    admin_email = os.getenv("DEV_ADMIN_EMAIL", DEFAULT_ADMIN_EMAIL)
    admin_password, admin_generated = _resolve_password("DEV_ADMIN_PASSWORD")
    tech_name = os.getenv("DEV_TECH_NAME", "Tecnico Local")
    tech_email = os.getenv("DEV_TECH_EMAIL", DEFAULT_TECH_EMAIL)
    tech_password, tech_generated = _resolve_password("DEV_TECH_PASSWORD")
    client_name = os.getenv("DEV_CLIENT_NAME", "Cliente Local")
    client_email = os.getenv("DEV_CLIENT_EMAIL", DEFAULT_CLIENT_EMAIL)
    client_password, client_generated = _resolve_password("DEV_CLIENT_PASSWORD")
    platform_name = os.getenv("DEV_PLATFORM_NAME", "Equipo de Plataforma")
    platform_email = os.getenv("DEV_PLATFORM_EMAIL", DEFAULT_PLATFORM_EMAIL)
    platform_password, platform_generated = _resolve_password(
        "DEV_PLATFORM_PASSWORD"
    )

    demo_tenant = None
    seeded = None
    client = None
    demo_tickets_seeded = False

    if postgres_configured():
        if demo_seed_enabled():
            # El esquema debe existir antes de sembrar: el hook de arranque de
            # FastAPI aplica las migraciones despues de este punto.
            initialize_database()
            spec = DemoTenantSpec(
                company_name=os.getenv("DEV_COMPANY_NAME", DEMO_COMPANY_NAME),
                company_email=os.getenv(
                    "DEV_COMPANY_EMAIL", DEMO_COMPANY_EMAIL
                ),
                company_contact=os.getenv(
                    "DEV_COMPANY_CONTACT", DEMO_COMPANY_CONTACT
                ),
                company_phone=os.getenv(
                    "DEV_COMPANY_PHONE", DEMO_COMPANY_PHONE
                ),
                platform_admin=DemoAccount(
                    name=platform_name,
                    email=platform_email,
                    password=platform_password,
                    role="administrador",
                ),
                administrator=DemoAccount(
                    name=admin_name,
                    email=admin_email,
                    password=admin_password,
                    role="administrador",
                ),
                technician=DemoAccount(
                    name=tech_name,
                    email=tech_email,
                    password=tech_password,
                    role="tecnico",
                ),
                client=DemoAccount(
                    name=client_name,
                    email=client_email,
                    password=client_password,
                    role="cliente",
                ),
            )
            try:
                demo_tenant = seed_demo_tenant(spec)
            except DemoSeedError as exc:
                raise SystemExit(
                    f"Error al crear el tenant demo: {exc}"
                ) from exc
    else:
        try:
            seeded = seed_demo_users(
                get_user_repository(),
                admin_name=admin_name,
                admin_email=admin_email,
                admin_password=admin_password,
                tech_name=tech_name,
                tech_email=tech_email,
                tech_password=tech_password,
            )
            client = seed_sla_demo_client(
                get_user_repository(),
                name=client_name,
                email=client_email,
                password=client_password,
            )
            demo_tickets_seeded = should_seed_demo_tickets()
            if demo_tickets_seeded:
                seed_sla_demo_tickets(
                    requester_id=client.id,
                    administrator_id=seeded["administrador"].id,
                    technician_id=seeded["tecnico"].id,
                    technician_name=seeded["tecnico"].name,
                    tickets=get_ticket_repository(),
                    assignments=get_assignment_log(),
                )
        except (EmailAlreadyExistsError, RegistrationValidationError) as exc:
            raise SystemExit(
                f"Error al crear los datos de desarrollo: {exc}"
            ) from exc

    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "8000"))

    print("")
    print("HelpDesk API")
    print(f"  API:     http://{host}:{port}")
    print(f"  Swagger: http://{host}:{port}/docs")
    print(f"  Health:  http://{host}:{port}/health")
    print("")
    if demo_tenant is not None:
        print(f"Empresa demo: {demo_tenant.company.name}")
        print("Usuarios de demostracion:")
        _print_credentials(
            "plataforma",
            platform_email,
            platform_password,
            platform_generated,
            "DEV_PLATFORM_PASSWORD",
            demo_tenant.platform_admin,
        )
        _print_credentials(
            "administrador",
            admin_email,
            admin_password,
            admin_generated,
            "DEV_ADMIN_PASSWORD",
            demo_tenant.administrator,
        )
        _print_credentials(
            "tecnico",
            tech_email,
            tech_password,
            tech_generated,
            "DEV_TECH_PASSWORD",
            demo_tenant.technician,
        )
        _print_credentials(
            "cliente",
            client_email,
            client_password,
            client_generated,
            "DEV_CLIENT_PASSWORD",
            demo_tenant.client,
        )
        print("")
        print("PostgreSQL: los datos se conservan entre reinicios.")
        print("Tickets demo de SLA: uno en riesgo, uno incumplido, uno en")
        print("tiempo y uno resuelto. Entra en Notificaciones como")
        print("administrador o tecnico para ver las alertas.")
    elif seeded is not None and client is not None:
        print("Usuarios de desarrollo:")
        _print_credentials(
            "administrador",
            admin_email,
            admin_password,
            admin_generated,
            "DEV_ADMIN_PASSWORD",
            seeded["administrador"],
        )
        _print_credentials(
            "tecnico",
            tech_email,
            tech_password,
            tech_generated,
            "DEV_TECH_PASSWORD",
            seeded["tecnico"],
        )
        _print_credentials(
            "cliente",
            client_email,
            client_password,
            client_generated,
            "DEV_CLIENT_PASSWORD",
            client,
        )
        print("")
        if demo_tickets_seeded:
            print("Tickets demo de SLA: uno en riesgo, uno incumplido, uno en")
            print("tiempo y uno resuelto. Entra en Notificaciones como")
            print("administrador o tecnico para ver las alertas.")
            print("")
            print("Datos en memoria: se pierden al detener el servidor.")
    else:
        print("PostgreSQL configurado sin HELPDESK_SEED_DEMO=1.")
        print("No se crearon cuentas ni datos demo.")
    print("Pulsa Ctrl+C para detenerlo.")
    print("")

    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    main()
