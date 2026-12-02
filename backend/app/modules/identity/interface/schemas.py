"""Esquemas HTTP del modulo identity (RF-1, RF-3, RF-9).

La validacion semantica (longitudes con trim, sintaxis de email,
contrasena intacta) vive en el dominio y el caso de uso; aqui solo se
exige presencia y tipo, y se rechazan campos extra. La respuesta nunca
incluye contrasena ni hash.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict


class RegisterRequest(BaseModel):
    """Cuerpo de POST /api/auth/register."""

    model_config = ConfigDict(extra="forbid")

    name: str
    email: str
    password: str
    role: str


class LoginRequest(BaseModel):
    """Cuerpo de POST /api/auth/login."""

    model_config = ConfigDict(extra="forbid")

    email: str
    password: str


class UserResponse(BaseModel):
    """Usuario devuelto al registrarse (sin contrasena ni hash)."""

    id: str
    name: str
    email: str
    role: str


class RegisteredUserResponse(UserResponse):
    """Cuenta creada por el autorregistro y su solicitud de rol (RF-2)."""

    requested_role: str | None
    role_request_status: Literal["ninguna", "pendiente"]


class MeResponse(BaseModel):
    """Identidad devuelta por GET /api/auth/me (RF-7)."""

    id: str
    email: str
    role: str


class TechnicianResponse(BaseModel):
    """Tecnico del directorio (RF-31): solo identificador y nombre.

    Nunca incluye correo, hash, rol ni otros datos de credenciales
    (RF-35.4).
    """

    id: str
    name: str


class UserRepresentation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    name: str
    email: str
    phone: str | None
    company_id: str | None
    role: Literal["cliente", "tecnico", "supervisor", "administrador"]
    status: Literal["active", "deactivated"]
    invitation_status: Literal["pending", "accepted"]


class CreateUserRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    email: str
    role: str
    phone: str | None = None


class UpdateUserRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = None
    email: str | None = None
    phone: str | None = None


class UpdateRoleRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Literal["cliente", "tecnico", "supervisor", "administrador"]


class UpdateStatusRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["active", "deactivated"]


class AcceptInvitationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    password: str


class UnassignedAccountResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    name: str
    email: str
    role: str
    status: str
