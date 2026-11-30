-- Identifica solo tickets creados por la semilla; no deduce datos heredados.
CREATE TABLE demo_ticket_seeds (
    seed_key text PRIMARY KEY,
    ticket_id uuid NOT NULL UNIQUE REFERENCES tickets(id) ON DELETE RESTRICT
);
