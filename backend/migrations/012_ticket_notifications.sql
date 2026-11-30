-- No se reconstruyen notificaciones que solo existieron en memoria.
CREATE TABLE ticket_notifications (
    registration_order bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    id uuid NOT NULL UNIQUE,
    company_id uuid REFERENCES companies(id),
    recipient_id uuid NOT NULL REFERENCES users(id),
    ticket_id uuid NOT NULL REFERENCES tickets(id),
    ticket_title text NOT NULL,
    type text NOT NULL,
    actor_id text NOT NULL,
    created_at timestamptz NOT NULL,
    previous_value text,
    new_value text,
    read_at timestamptz,
    dedupe_key text UNIQUE
);
CREATE INDEX ticket_notifications_recipient_idx
    ON ticket_notifications (recipient_id, created_at DESC, registration_order DESC);
CREATE INDEX ticket_notifications_company_idx
    ON ticket_notifications (company_id, created_at DESC, registration_order DESC);
