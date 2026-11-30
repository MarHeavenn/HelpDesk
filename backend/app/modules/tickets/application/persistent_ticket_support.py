"""Colaboradores locales para casos de uso con ticket bloqueado."""

from app.modules.tickets.infrastructure.ticket_modification_log import (
    InMemoryTicketModificationLog,
)


class LockedTicketRepository:
    def __init__(self, ticket):
        self.ticket = ticket

    def find_by_id(self, _ticket_id):
        return self.ticket


class TransactionModificationLog:
    def __init__(self, conn):
        self.conn = conn

    def add(self, modification):
        InMemoryTicketModificationLog().add(modification, self.conn)
