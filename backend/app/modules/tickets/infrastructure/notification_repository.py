"""Repositorio en memoria de notificaciones de ticket (HU-15, RF-146).

Mismo contrato y patron que los demas repositorios en memoria de
`tickets`: `add`, busquedas de lectura, `count` y `clear`, con singleton
`get_notification_repository()`. Sustituible por un adaptador PostgreSQL
sin cambiar los casos de uso.

Las notificaciones se conservan en orden de alta. La lectura devuelve
siempre de la mas reciente a la mas antigua; cuando dos comparten
`created_at`, el desempate es por orden de registro descendente, de modo
que el orden es determinista (RF-147). El repositorio no conoce reglas de
visibilidad ni de destinatarios: eso vive en la capa de aplicacion.

`find_by_dedupe_key` permite que las alertas de SLA de HU-16 no se
repitan para el mismo evento (RF-158). Las notificaciones de HU-15 no
tienen clave y nunca coinciden.
"""

from threading import Lock
from uuid import UUID

from psycopg.pq import TransactionStatus

from app.infrastructure.db import connection, in_memory_fallback_enabled, postgres_configured

from app.modules.tickets.domain.entities import TicketNotification


class InMemoryNotificationRepository:
    """Guarda notificaciones y las lee ordenadas por fecha descendente."""

    def __init__(self) -> None:
        self._items: list[TicketNotification] = []
        self._dedupe_lock = Lock()

    def add(self, notification: TicketNotification, conn=None) -> None:
        """Anade una notificacion al final del registro."""
        if conn is None and not postgres_configured():
            self._require_memory()
            self._items.append(notification)
            return
        if conn is None:
            with connection() as owned:
                self.add(notification, owned)
            return
        if conn.info.transaction_status == TransactionStatus.IDLE:
            conn.execute("BEGIN")
        with conn.transaction():
            self._insert(notification, conn)

    @staticmethod
    def _insert(notification, conn, *, deduplicate=False):
        suffix = " ON CONFLICT (dedupe_key) DO NOTHING" if deduplicate else ""
        return conn.execute(
            """INSERT INTO ticket_notifications
               (id,company_id,recipient_id,ticket_id,ticket_title,type,actor_id,
                created_at,previous_value,new_value,read_at,dedupe_key)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""" + suffix,
            (notification.id, notification.company_id, notification.recipient_id,
             notification.ticket_id, notification.ticket_title, notification.type,
             notification.actor_id, notification.created_at, notification.previous_value,
             notification.new_value, notification.read_at, notification.dedupe_key),
        ).rowcount == 1

    def add_if_new(self, notification: TicketNotification) -> bool:
        """Inserta una alerta con clave solo si no existe, de forma atomica."""
        if notification.dedupe_key is None:
            raise ValueError("dedupe_key is required")
        if postgres_configured():
            with connection() as conn:
                return self._insert(notification, conn, deduplicate=True)
        self._require_memory()
        with self._dedupe_lock:
            if self.find_by_dedupe_key(notification.dedupe_key) is not None:
                return False
            self.add(notification)
            return True

    def find_by_id(self, notification_id: str) -> TicketNotification | None:
        """Busca por identificador; None si no existe o no es texto."""
        if not isinstance(notification_id, str):
            return None
        if postgres_configured():
            try:
                notification_id = str(UUID(notification_id))
            except ValueError:
                return None
            rows = self._sql_list("id=%s", (notification_id,))
            return rows[0] if rows else None
        self._require_memory()
        for notification in self._items:
            if notification.id == notification_id:
                return notification
        return None

    def list_by_recipient(self, recipient_id: str) -> list[TicketNotification]:
        """Notificaciones dirigidas al usuario, de la mas reciente a la mas
        antigua (RF-147)."""
        if postgres_configured():
            try:
                recipient_id = str(UUID(recipient_id))
            except (ValueError, TypeError, AttributeError):
                return []
            return self._sql_list("recipient_id=%s", (recipient_id,))
        self._require_memory()
        return self._ordered(
            lambda notification: notification.recipient_id == recipient_id
        )

    def find_by_dedupe_key(
        self, dedupe_key: str
    ) -> TicketNotification | None:
        """Busca una alerta por su clave de deduplicacion (HU-16, RF-158)."""
        if postgres_configured():
            rows = self._sql_list("dedupe_key=%s", (dedupe_key,))
            return rows[0] if rows else None
        self._require_memory()
        for notification in self._items:
            if notification.dedupe_key == dedupe_key:
                return notification
        return None

    def list_by_company(self, company_id: str | None) -> list[TicketNotification]:
        """Notificaciones de la empresa, de la mas reciente a la mas antigua.

        Compara `company_id` por igualdad, de modo que el ambito sin empresa
        (`None`) tambien se resuelve (RF-148).
        """
        if postgres_configured():
            return self._sql_list("company_id IS NOT DISTINCT FROM %s", (company_id,))
        self._require_memory()
        return self._ordered(
            lambda notification: notification.company_id == company_id
        )

    def _ordered(self, predicate) -> list[TicketNotification]:
        indexed = [
            (index, notification)
            for index, notification in enumerate(self._items)
            if predicate(notification)
        ]
        indexed.sort(key=lambda pair: (pair[1].created_at, pair[0]), reverse=True)
        return [notification for _, notification in indexed]

    def count(self) -> int:
        """Numero de notificaciones almacenadas."""
        if postgres_configured():
            with connection() as conn:
                return conn.execute("SELECT count(*) AS n FROM ticket_notifications").fetchone()["n"]
        self._require_memory()
        return len(self._items)

    def clear(self) -> None:
        """Vacia el repositorio (apoyo para pruebas)."""
        if postgres_configured():
            raise RuntimeError("clear solo está disponible en el seam de memoria")
        self._require_memory()
        self._items.clear()

    @staticmethod
    def _sql_list(where, args):
        with connection() as conn:
            rows = conn.execute(
                """SELECT id::text AS id, company_id::text AS company_id,
                          recipient_id::text AS recipient_id, ticket_id::text AS ticket_id,
                          ticket_title,type,actor_id,created_at,previous_value,new_value,
                          read_at,dedupe_key FROM ticket_notifications WHERE """
                + where + " ORDER BY created_at DESC, registration_order DESC", args
            ).fetchall()
        return [TicketNotification(**row) for row in rows]

    def mark_read(self, notification_id, actor_id, read_at):
        if postgres_configured():
            with connection() as conn:
                row = conn.execute(
                    """UPDATE ticket_notifications SET read_at=COALESCE(read_at,%s)
                       WHERE id=%s AND recipient_id=%s RETURNING id::text AS id""",
                    (read_at, notification_id, actor_id),
                ).fetchone()
            return self.find_by_id(notification_id) if row else None
        self._require_memory()
        item = self.find_by_id(notification_id)
        if item is None or item.recipient_id != actor_id:
            return None
        if item.read_at is None:
            item.read_at = read_at
        return item

    def mark_all_read(self, actor_id, read_at):
        if postgres_configured():
            with connection() as conn:
                return conn.execute(
                    """UPDATE ticket_notifications SET read_at=%s
                       WHERE recipient_id=%s AND read_at IS NULL""",
                    (read_at, actor_id),
                ).rowcount
        self._require_memory()
        items = self.list_by_recipient(actor_id)
        unread = [item for item in items if item.read_at is None]
        for item in unread:
            item.read_at = read_at
        return len(unread)

    @staticmethod
    def _require_memory():
        if not in_memory_fallback_enabled():
            raise RuntimeError("Configura PostgreSQL o habilita el seam de memoria")


_notifications = InMemoryNotificationRepository()


def get_notification_repository() -> InMemoryNotificationRepository:
    """Devuelve el repositorio compartido de notificaciones."""
    return _notifications
