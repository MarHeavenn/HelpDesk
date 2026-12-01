"""Configuración SLA persistente; memoria solo como seam explícito de pruebas.

El ámbito global de HU-14 y las políticas empresariales existentes se guardan
por separado. Los valores predeterminados solo se usan si no existe el ámbito;
una configuración empresarial incompleta se rechaza sin inventar valores.
"""

from collections.abc import Mapping

from app.infrastructure.db import connection, in_memory_fallback_enabled, postgres_configured
from app.modules.sla.domain.policy_config import (
    DEFAULT_SLA_TARGET_MINUTES,
    SLA_PRIORITIES,
)


class InMemorySlaPolicyRepository:
    """Guarda los minutos objetivo por prioridad, por ambito."""

    def __init__(self) -> None:
        self._by_scope: dict[str | None, dict[str, int]] = {
            None: dict(DEFAULT_SLA_TARGET_MINUTES)
        }

    def get_target_minutes(
        self, priority: str | None, company_id: str | None = None
    ) -> int | None:
        """Minutos objetivo de la prioridad; None si no aplica o no existe."""
        if not isinstance(priority, str):
            return None
        return self.get_all(company_id).get(priority)

    def get_all(self, company_id: str | None = None) -> dict[str, int]:
        """Copia de la configuracion completa en orden de catalogo."""
        if postgres_configured():
            with connection() as conn:
                if company_id is None:
                    row = conn.execute(
                        """SELECT critical_minutes, high_minutes, medium_minutes, low_minutes
                           FROM sla_global_policy WHERE singleton=true"""
                    ).fetchone()
                    if row is None:
                        return dict(DEFAULT_SLA_TARGET_MINUTES)
                    return dict(zip(SLA_PRIORITIES, (
                        row["critical_minutes"], row["high_minutes"],
                        row["medium_minutes"], row["low_minutes"],
                    )))
                rows = conn.execute(
                    "SELECT priority,target_minutes FROM sla_policies WHERE company_id=%s",
                    (company_id,),
                ).fetchall()
            if not rows:
                return dict(DEFAULT_SLA_TARGET_MINUTES)
            scope = {row["priority"]: row["target_minutes"] for row in rows}
            if set(scope) != set(SLA_PRIORITIES):
                raise RuntimeError("Configuración SLA empresarial incompleta")
            return {priority: scope[priority] for priority in SLA_PRIORITIES}
        self._require_memory()
        scope = self._scope(company_id)
        return {priority: scope[priority] for priority in SLA_PRIORITIES}

    def replace(
        self, targets: Mapping[str, int], company_id: str | None = None
    ) -> None:
        """Sustituye la configuracion completa de forma atomica (RF-77).

        `targets` debe traer las cuatro prioridades ya validadas; el mapa
        nuevo se construye por completo antes de asignarse, asi que una
        lectura nunca observa una mezcla de escrituras y gana el ultimo
        reemplazo.
        """
        if postgres_configured():
            with connection() as conn:
                if company_id is None:
                    conn.execute(
                        """INSERT INTO sla_global_policy
                           (singleton,critical_minutes,high_minutes,medium_minutes,low_minutes)
                           VALUES (true,%s,%s,%s,%s)
                           ON CONFLICT (singleton) DO UPDATE SET
                           critical_minutes=EXCLUDED.critical_minutes,
                           high_minutes=EXCLUDED.high_minutes,
                           medium_minutes=EXCLUDED.medium_minutes,
                           low_minutes=EXCLUDED.low_minutes""",
                        tuple(targets[priority] for priority in SLA_PRIORITIES),
                    )
                else:
                    for priority in SLA_PRIORITIES:
                        conn.execute(
                            """INSERT INTO sla_policies(company_id,priority,target_minutes)
                               VALUES (%s,%s,%s)
                               ON CONFLICT(company_id,priority) DO UPDATE
                               SET target_minutes=EXCLUDED.target_minutes""",
                            (company_id, priority, targets[priority]),
                        )
            return
        self._require_memory()
        self._by_scope[company_id] = {
            priority: targets[priority] for priority in SLA_PRIORITIES
        }

    def reset(self, company_id: str | None = None) -> None:
        """Devuelve el ambito a la semilla inicial de RF-71."""
        if postgres_configured():
            raise RuntimeError("reset solo está disponible en el seam de memoria")
        self._require_memory()
        self._by_scope[company_id] = dict(DEFAULT_SLA_TARGET_MINUTES)

    @staticmethod
    def _require_memory() -> None:
        if not in_memory_fallback_enabled():
            raise RuntimeError("Configura PostgreSQL o habilita el seam de memoria")

    def _scope(self, company_id: str | None) -> dict[str, int]:
        """Devuelve el mapa del ambito, creandolo con la semilla si falta."""
        scope = self._by_scope.get(company_id)
        if scope is None:
            scope = dict(DEFAULT_SLA_TARGET_MINUTES)
            self._by_scope[company_id] = scope
        return scope


_policies = InMemorySlaPolicyRepository()


def get_sla_policy_repository() -> InMemorySlaPolicyRepository:
    """Devuelve el repositorio compartido de la configuracion de SLA."""
    return _policies
