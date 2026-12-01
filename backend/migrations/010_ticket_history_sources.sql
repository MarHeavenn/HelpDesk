-- Nuevas fuentes de historial. No reconstruye eventos anteriores.
CREATE TABLE ticket_assignments (
    registration_order bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ticket_id uuid NOT NULL REFERENCES tickets(id) ON DELETE RESTRICT,
    previous_assignee_id uuid REFERENCES users(id) ON DELETE RESTRICT,
    new_assignee_id uuid NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    actor_id uuid NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    assigned_at timestamptz NOT NULL
);

CREATE INDEX ticket_assignments_ticket_order_idx
    ON ticket_assignments (ticket_id, registration_order);

-- Las filas heredadas conservan NULL: se desconoce su orden original.
CREATE SEQUENCE ticket_comments_registration_order_seq AS bigint;
ALTER TABLE ticket_comments ADD COLUMN registration_order bigint;
ALTER TABLE ticket_comments ALTER COLUMN registration_order
    SET DEFAULT nextval('ticket_comments_registration_order_seq');
ALTER SEQUENCE ticket_comments_registration_order_seq
    OWNED BY ticket_comments.registration_order;
CREATE UNIQUE INDEX ticket_comments_registration_order_unique
    ON ticket_comments (registration_order) WHERE registration_order IS NOT NULL;
CREATE INDEX ticket_comments_history_order_idx
    ON ticket_comments (ticket_id, created_at, registration_order);
