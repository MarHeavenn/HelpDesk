-- El ámbito global usado por HU-14 es distinto de las políticas por empresa.
-- No se modifica ni reconstruye la configuración empresarial existente.
CREATE TABLE sla_global_policy (
    singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton),
    critical_minutes integer NOT NULL CHECK (critical_minutes > 0),
    high_minutes integer NOT NULL CHECK (high_minutes > 0),
    medium_minutes integer NOT NULL CHECK (medium_minutes > 0),
    low_minutes integer NOT NULL CHECK (low_minutes > 0)
);
