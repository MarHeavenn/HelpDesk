-- Nuevos cambios de prioridad y estado; no inventa historial anterior.
CREATE TABLE ticket_modifications (
    sequence_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ticket_id uuid NOT NULL REFERENCES tickets(id) ON DELETE RESTRICT,
    field text NOT NULL CHECK (field IN ('priority', 'status')),
    previous_value text,
    new_value text NOT NULL,
    actor_id uuid NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    changed_at timestamptz NOT NULL
);

CREATE INDEX ticket_modifications_ticket_order_idx
    ON ticket_modifications (ticket_id, sequence_id);
