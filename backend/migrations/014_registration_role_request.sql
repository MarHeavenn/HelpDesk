-- Solicitud de rol tecnico en el autorregistro (RF-2, cambio aprobado).
-- Toda cuenta de autorregistro se crea como cliente. Si el usuario pide
-- tecnico, la solicitud queda pendiente de aprobacion por un administrador
-- (la aprobacion no forma parte de esta migracion).

ALTER TABLE users
    ADD COLUMN IF NOT EXISTS requested_role text,
    ADD COLUMN IF NOT EXISTS role_request_status text NOT NULL DEFAULT 'ninguna';

ALTER TABLE identity_invitation_accounts
    ADD COLUMN IF NOT EXISTS requested_role text,
    ADD COLUMN IF NOT EXISTS role_request_status text NOT NULL DEFAULT 'ninguna';

ALTER TABLE users
    ADD CONSTRAINT users_requested_role_check
        CHECK (requested_role IS NULL OR requested_role IN ('tecnico')),
    ADD CONSTRAINT users_role_request_status_check
        CHECK (role_request_status IN ('ninguna', 'pendiente')),
    ADD CONSTRAINT users_role_request_consistency_check
        CHECK ((role_request_status = 'pendiente') = (requested_role IS NOT NULL));

ALTER TABLE identity_invitation_accounts
    ADD CONSTRAINT identity_invitation_requested_role_check
        CHECK (requested_role IS NULL OR requested_role IN ('tecnico')),
    ADD CONSTRAINT identity_invitation_role_request_status_check
        CHECK (role_request_status IN ('ninguna', 'pendiente')),
    ADD CONSTRAINT identity_invitation_role_request_consistency_check
        CHECK ((role_request_status = 'pendiente') = (requested_role IS NOT NULL));
