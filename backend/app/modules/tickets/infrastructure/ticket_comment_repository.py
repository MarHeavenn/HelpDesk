"""Repositorio de comentarios SQL, con seam explícito en memoria."""

from uuid import UUID

from psycopg.pq import TransactionStatus

from app.infrastructure.db import connection, in_memory_fallback_enabled, postgres_configured

from app.modules.tickets.domain.entities import TicketComment


class InMemoryTicketCommentRepository:
    """Guarda comentarios por identificador y los lista por ticket."""

    def __init__(self) -> None:
        self._by_id: dict[str, TicketComment] = {}

    def add(self, comment: TicketComment, conn=None) -> None:
        """Guarda el comentario."""
        if conn is None and not postgres_configured():
            self._require_memory()
            self._by_id[comment.id] = comment
            return
        if conn is None:
            with connection() as owned:
                self.add(comment, owned)
            return
        if conn.info.transaction_status == TransactionStatus.IDLE:
            conn.execute("BEGIN")
        with conn.transaction():
            conn.execute(
                """INSERT INTO ticket_comments (id,ticket_id,author_id,body,created_at)
                   VALUES (%s,%s,%s,%s,%s)""",
                (comment.id, comment.ticket_id, comment.author_id, comment.body, comment.created_at),
            )

    def list_by_ticket(self, ticket_id: str) -> list[TicketComment]:
        """Comentarios del ticket, del mas antiguo al mas reciente.

        Los empates nuevos conservan el orden de registro; el orden de las
        filas heredadas con igual fecha se desconoce.
        """
        if postgres_configured():
            try:
                ticket_id = str(UUID(ticket_id))
            except (ValueError, TypeError, AttributeError):
                return []
            with connection() as conn:
                rows = conn.execute(
                    """SELECT id::text AS id, ticket_id::text AS ticket_id,
                              author_id::text AS author_id, body, created_at
                       FROM ticket_comments WHERE ticket_id=%s
                       ORDER BY created_at, registration_order NULLS FIRST""",
                    (ticket_id,),
                ).fetchall()
            return [TicketComment(**row) for row in rows]
        self._require_memory()
        comments = [
            comment
            for comment in self._by_id.values()
            if comment.ticket_id == ticket_id
        ]
        comments.sort(key=lambda comment: comment.created_at)
        return comments

    def count(self) -> int:
        """Numero de comentarios almacenados."""
        if postgres_configured():
            with connection() as conn:
                return conn.execute("SELECT count(*) AS total FROM ticket_comments").fetchone()["total"]
        self._require_memory()
        return len(self._by_id)

    def clear(self) -> None:
        """Vacia el repositorio (apoyo para pruebas)."""
        if postgres_configured():
            raise RuntimeError("clear solo está disponible en el seam de memoria")
        self._require_memory()
        self._by_id.clear()

    @staticmethod
    def _require_memory() -> None:
        if not in_memory_fallback_enabled():
            raise RuntimeError("Configura PostgreSQL o habilita el seam de memoria")


_comments = InMemoryTicketCommentRepository()


def get_ticket_comment_repository() -> InMemoryTicketCommentRepository:
    """Devuelve el repositorio compartido de comentarios."""
    return _comments
