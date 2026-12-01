"""Registro en memoria de asignaciones de tickets, append-only (RF-37).

Mismo contrato y patron que `InMemoryTicketModificationLog` de este
modulo (y que `InMemorySessionStore` de `identity`): `add`,
`list_by_ticket`, `count` y `clear`, con singleton
`get_assignment_log()`. Sustituible por un adaptador PostgreSQL (tabla
`ticket_assignments`, indice `(ticket_id, assigned_at)`, seccion 3 del
plan) sin cambiar los casos de uso.

El registro es acumulativo: solo se anaden asignaciones efectivas (lo
decide el caso de uso; la repeticion del tecnico vigente no se registra)
y nada se elimina ni se sobreescribe por altas posteriores. Los registros
se conservan en orden de alta y un empate de `assigned_at` no fija orden
entre ellos (RF-37). El registro es la auditoria del ticket, aparte del
estado vigente: es interno y no se expone por ninguna operacion publica
ni forma parte de las respuestas de ticket.
"""

from uuid import UUID

from psycopg.pq import TransactionStatus

from app.infrastructure.db import connection, in_memory_fallback_enabled, postgres_configured
from app.modules.tickets.domain.entities import AssignmentRecord


class InMemoryAssignmentLog:
    """Guarda asignaciones en orden de alta, sin eliminarlas."""

    def __init__(self) -> None:
        self._records: list[AssignmentRecord] = []

    def add(self, record: AssignmentRecord, conn=None) -> None:
        """Anade un registro al final; nunca sobreescribe ni elimina."""
        if conn is None and not postgres_configured():
            self._require_memory()
            self._records.append(record)
            return
        if conn is None:
            with connection() as owned:
                self.add(record, owned)
            return
        if conn.info.transaction_status == TransactionStatus.IDLE:
            conn.execute("BEGIN")
        with conn.transaction():
            conn.execute(
                """INSERT INTO ticket_assignments
                   (ticket_id, previous_assignee_id, new_assignee_id, actor_id, assigned_at)
                   VALUES (%s, %s, %s, %s, %s)""",
                (record.ticket_id, record.previous_assignee_id, record.new_assignee_id,
                 record.actor_id, record.assigned_at),
            )

    def list_by_ticket(self, ticket_id: str) -> list[AssignmentRecord]:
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
                    """SELECT ticket_id::text AS ticket_id,
                              previous_assignee_id::text AS previous_assignee_id,
                              new_assignee_id::text AS new_assignee_id,
                              actor_id::text AS actor_id, assigned_at
                       FROM ticket_assignments WHERE ticket_id=%s
                       ORDER BY registration_order""",
                    (ticket_id,),
                ).fetchall()
            return [AssignmentRecord(**row) for row in rows]
        self._require_memory()
        return [
            record for record in self._records if record.ticket_id == ticket_id
        ]

    def count(self) -> int:
        """Numero de registros almacenados de todos los tickets."""
        if postgres_configured():
            with connection() as conn:
                return conn.execute("SELECT count(*) AS total FROM ticket_assignments").fetchone()["total"]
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


_assignments = InMemoryAssignmentLog()


def get_assignment_log() -> InMemoryAssignmentLog:
    """Devuelve el registro compartido de asignaciones."""
    return _assignments
