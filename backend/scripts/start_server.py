"""Arranque ordinario o demostración explícita; no imprime credenciales."""

import os

import uvicorn

from app.modules.identity.infrastructure.user_repository import InMemoryUserRepository
from scripts.seed_demo_identity import seed_demo_identity
from scripts.seed_demo_tickets import seed_demo_tickets


def prepare_demo(environment):
    identity = seed_demo_identity(environment)
    users = InMemoryUserRepository()
    client = users.find_by_email("cliente@helpdesk.dev")
    admin = users.find_by_email("admin.empresa@helpdesk.dev")
    technician = users.find_by_email("tecnico@helpdesk.dev")
    seed_demo_tickets(identity.company_id, client.id, admin.id, technician.id, technician.name)


def prepare_if_enabled(environment):
    mode = environment.get("HELPDESK_DEMO", "0")
    if mode not in ("0", "1"):
        raise ValueError("HELPDESK_DEMO debe ser 0 o 1")
    if mode == "1":
        prepare_demo(environment)


def main():
    prepare_if_enabled(os.environ)
    uvicorn.run("app.main:app", host=os.getenv("HOST", "0.0.0.0"),
                port=int(os.getenv("PORT", "8000")))


if __name__ == "__main__":
    main()
