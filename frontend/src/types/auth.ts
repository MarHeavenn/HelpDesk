/** Rol que el usuario puede solicitar al registrarse (RF-2). */
export type RequestableRole = 'cliente' | 'tecnico'

/** Valores del formulario de registro (RF-1). */
export interface RegisterFormValues {
  name: string
  email: string
  password: string
  role: RequestableRole
}

/** Cuerpo de POST /api/auth/register. La cuenta siempre se crea como cliente (RF-2). */
export interface RegisterRequest {
  name: string
  email: string
  password: string
  role: RequestableRole
}

/** Respuesta de POST /api/auth/register con la solicitud de rol. */
export interface RegisteredUser {
  id: string
  name: string
  email: string
  role: 'cliente'
  requested_role: 'tecnico' | null
  role_request_status: 'ninguna' | 'pendiente'
}

export interface RegisterErrors {
  name?: string
  email?: string
  password?: string
}
