"""Registro en memoria de modificaciones de tickets, append-only (RF-26).

Mismo contrato y patron que `InMemorySessionStore` de `identity` y
`InMemoryTicketRepository` de este modulo: `add`, `list_by_ticket`,
`count` y `clear`, con singleton `get_ticket_modification_log()`.
Sustituible por un adaptador PostgreSQL (tabla `ticket_modifications`,
indice `(ticket_id, changed_at)`) sin cambiar los casos de uso.

El registro es acumulativo: solo se anaden cambios efectivos (lo decide
el caso de uso) y nada se elimina ni se sobreescribe por altas
posteriores. Los registros se conservan en orden de alta y un empate de
`changed_at` no fija orden entre ellos (RF-26). El registro es interno:
no se expone por ninguna operacion publica.
"""

from uuid import UUID

from psycopg.pq import TransactionStatus

from app.infrastructure.db import connection, in_memory_fallback_enabled, postgres_configured
from app.modules.tickets.domain.entities import TicketModification


class InMemoryTicketModificationLog:
    """Guarda modificaciones en orden de alta, sin eliminarlas."""

    def __init__(self) -> None:
        self._records: list[TicketModification] = []

    def add(self, modification: TicketModification, conn=None) -> None:
        """Anade un registro al final; nunca sobreescribe ni elimina."""
        if conn is None and not postgres_configured():
            self._require_memory()
            self._records.append(modification)
            return
        if conn is None:
            with connection() as owned:
                self.add(modification, owned)
            return
        if conn.info.transaction_status == TransactionStatus.IDLE:
            conn.execute("BEGIN")
        with conn.transaction():
            conn.execute(
                """INSERT INTO ticket_modifications
                   (ticket_id, field, previous_value, new_value, actor_id, changed_at)
                   VALUES (%s, %s, %s, %s, %s, %s)""",
                (modification.ticket_id, modification.field, modification.previous_value,
                 modification.new_value, modification.actor_id, modification.changed_at),
            )

    def list_by_ticket(self, ticket_id: str) -> list[TicketModification]:
        """Registros del ticket, en orden de alta.

        Devuelve una lista vacia si el ticket no tiene registros. La
        lectura no altera el registro.
        """
        if postgres_configured():
            try:
                ticket_id = str(UUID(ticket_id))
            except (ValueError, TypeError, AttributeError):
                return []
            with connection() as conn:
                rows = conn.execute(
                    """SELECT ticket_id::text AS ticket_id, field, previous_value,
                              new_value, actor_id::text AS actor_id, changed_at
                       FROM ticket_modifications WHERE ticket_id = %s
                       ORDER BY sequence_id""",
                    (ticket_id,),
                ).fetchall()
            return [TicketModification(**row) for row in rows]
        self._require_memory()
        return [
            modification
            for modification in self._records
            if modification.ticket_id == ticket_id
        ]

    def count(self) -> int:
        """Numero de registros almacenados de todos los tickets."""
        if postgres_configured():
            with connection() as conn:
                return conn.execute("SELECT count(*) AS total FROM ticket_modifications").fetchone()["total"]
        self._require_memory()
        return len(self._records)

    def clear(self) -> None:
        """Vacia el registro (apoyo para pruebas)."""
        if postgres_configured():
            raise RuntimeError("clear solo está disponible en el seam de memoria")
        self._require_memory()
        self._records.clear()

    @staticmethod
    def _require_memory() -> None:
        if not in_memory_fallback_enabled():
            raise RuntimeError("Configura PostgreSQL o habilita el seam de memoria")


_modifications = InMemoryTicketModificationLog()


def get_ticket_modification_log() -> InMemoryTicketModificationLog:
    """Devuelve el registro compartido de modificaciones."""
    return _modifications
