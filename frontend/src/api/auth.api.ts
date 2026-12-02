import { request } from '@/api/httpClient'
import type { RegisteredUser, RegisterRequest } from '@/types/auth'
import type { AuthUser } from '@/types/domain'

interface UserResponse {
  id: string
  name: string
  email: string
  role: AuthUser['role']
}

interface MeResponse {
  id: string
  email: string
  role: AuthUser['role']
}

/** Contrato HTTP de autenticación de HU-01. */
export const authApi = {
  login(email: string, password: string): Promise<AuthUser> {
    return request<UserResponse>('/api/auth/login', {
      method: 'POST',
      body: { email, password },
    })
  },

  async me(): Promise<AuthUser> {
    const me = await request<MeResponse>('/api/auth/me')
    return { ...me, name: me.email }
  },

  /** Crea una cuenta de cliente con su solicitud de rol; no inicia sesión. */
  register(data: RegisterRequest): Promise<RegisteredUser> {
    return request<RegisteredUser>('/api/auth/register', {
      method: 'POST',
      body: {
        name: data.name,
        email: data.email,
        password: data.password,
        role: data.role,
      },
    })
  },

  async logout(): Promise<void> {
    await request<void>('/api/auth/logout', { method: 'POST' })
  },
}
