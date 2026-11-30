"""Coordinación SQL de operaciones sobre un ticket."""

from contextlib import contextmanager

from psycopg.pq import TransactionStatus

from app.infrastructure.db import connection
from app.modules.tickets.infrastructure.ticket_repository import (
    InMemoryTicketRepository,
)


@contextmanager
def ticket_transaction(ticket_id: str, *, conn=None, after_commit=None):
    """Bloquea el ticket; solo la conexión propia confirma y publica efectos."""
    if conn is not None:
        if after_commit is not None:
            raise ValueError("el llamador debe gestionar el callback post-commit")
        if conn.info.transaction_status == TransactionStatus.IDLE:
            conn.execute("BEGIN")
        with conn.transaction():
            ticket = InMemoryTicketRepository().find_by_id_for_update(ticket_id, conn)
            yield ticket, conn
        return

    with connection() as owned:
        ticket = InMemoryTicketRepository().find_by_id_for_update(ticket_id, owned)
        yield ticket, owned
    if after_commit is not None:
        after_commit()
