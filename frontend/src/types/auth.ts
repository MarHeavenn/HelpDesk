/** Valores del formulario de registro (RF-1). */
export interface RegisterFormValues {
  name: string
  email: string
  password: string
}

/** Cuerpo de POST /api/auth/register. El rol es siempre `cliente` (RF-2). */
export interface RegisterRequest extends RegisterFormValues {
  role: 'cliente'
}

export interface RegisterErrors {
  name?: string
  email?: string
  password?: string
}
