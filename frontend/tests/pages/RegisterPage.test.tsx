import { afterEach, describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'

import { authApi } from '@/api/auth.api'
import { ApiError } from '@/api/httpClient'
import RegisterPage from '@/pages/RegisterPage'

function renderRegister() {
  return render(
    <MemoryRouter initialEntries={['/register']}>
      <Routes>
        <Route path="/register" element={<RegisterPage />} />
        <Route path="/login" element={<p>pantalla de login</p>} />
      </Routes>
    </MemoryRouter>,
  )
}

async function fillForm(name: string, email: string, password: string) {
  const user = userEvent.setup()
  if (name) await user.type(screen.getByLabelText(/^nombre completo$/i), name)
  if (email) await user.type(screen.getByLabelText(/correo electrónico/i), email)
  if (password) await user.type(screen.getByLabelText(/^contraseña$/i), password)
  return user
}

afterEach(() => {
  vi.restoreAllMocks()
})

describe('RegisterPage', () => {
  it('valida los campos antes de llamar a la API', async () => {
    const register = vi.spyOn(authApi, 'register')
    renderRegister()

    const user = await fillForm('', '', '')
    await user.click(screen.getByRole('button', { name: 'Crear cuenta' }))

    expect(screen.getByText('Ingresa tu nombre')).toBeInTheDocument()
    expect(screen.getByText('Ingresa tu correo')).toBeInTheDocument()
    expect(screen.getByText('Ingresa tu contraseña')).toBeInTheDocument()
    expect(register).not.toHaveBeenCalled()
  })

  it('exige al menos 8 caracteres en la contraseña', async () => {
    const register = vi.spyOn(authApi, 'register')
    renderRegister()

    const user = await fillForm('Ana Torres', 'ana@example.com', 'Corta12')
    await user.click(screen.getByRole('button', { name: 'Crear cuenta' }))

    expect(
      screen.getByText('La contraseña debe tener al menos 8 caracteres'),
    ).toBeInTheDocument()
    expect(register).not.toHaveBeenCalled()
  })

  it('crea la cuenta como cliente y muestra la confirmación', async () => {
    const register = vi.spyOn(authApi, 'register').mockResolvedValue({
      id: 'u9',
      name: 'Ana Torres',
      email: 'ana@example.com',
      role: 'cliente',
      requested_role: null,
      role_request_status: 'ninguna',
    })
    renderRegister()

    const user = await fillForm('  Ana Torres  ', ' ana@example.com ', 'Secreto123')
    await user.click(screen.getByRole('button', { name: 'Crear cuenta' }))

    expect(
      await screen.findByText('Cuenta creada. Ya puedes iniciar sesión.'),
    ).toBeInTheDocument()
    expect(register).toHaveBeenCalledWith({
      name: 'Ana Torres',
      email: 'ana@example.com',
      password: 'Secreto123',
      role: 'cliente',
    })
    expect(screen.getByRole('link', { name: 'Inicia sesión' })).toHaveAttribute(
      'href',
      '/login',
    )
  })

  it('envía la solicitud de técnico y avisa de que queda pendiente', async () => {
    const register = vi.spyOn(authApi, 'register').mockResolvedValue({
      id: 'u10',
      name: 'Ana Torres',
      email: 'ana@example.com',
      role: 'cliente',
      requested_role: 'tecnico',
      role_request_status: 'pendiente',
    })
    renderRegister()

    const user = await fillForm('Ana Torres', 'ana@example.com', 'Secreto123')
    await user.selectOptions(screen.getByLabelText(/rol solicitado/i), 'tecnico')
    await user.click(screen.getByRole('button', { name: 'Crear cuenta' }))

    expect(
      await screen.findByText(/Tu solicitud de Técnico queda pendiente/),
    ).toBeInTheDocument()
    expect(register).toHaveBeenCalledWith({
      name: 'Ana Torres',
      email: 'ana@example.com',
      password: 'Secreto123',
      role: 'tecnico',
    })
  })

  it('muestra el aviso de correo duplicado bajo el campo de correo', async () => {
    vi.spyOn(authApi, 'register').mockRejectedValue(
      new ApiError(409, 'email already registered'),
    )
    renderRegister()

    const user = await fillForm('Ana Torres', 'ana@example.com', 'Secreto123')
    await user.click(screen.getByRole('button', { name: 'Crear cuenta' }))

    expect(await screen.findByText('Este correo ya está registrado')).toBeInTheDocument()
    const email = screen.getByLabelText(/correo electrónico/i)
    expect(email).toHaveAttribute('aria-invalid', 'true')
    expect(email).toBeEnabled()
  })

  it('muestra el detalle del servidor ante un error de validación 422', async () => {
    vi.spyOn(authApi, 'register').mockRejectedValue(
      new ApiError(422, 'role must be cliente'),
    )
    renderRegister()

    const user = await fillForm('Ana Torres', 'ana@example.com', 'Secreto123')
    await user.click(screen.getByRole('button', { name: 'Crear cuenta' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('role must be cliente')
  })

  it('muestra un aviso general y reactiva el formulario si falla la red', async () => {
    vi.spyOn(authApi, 'register').mockRejectedValue(new Error('network down'))
    renderRegister()

    const user = await fillForm('Ana Torres', 'ana@example.com', 'Secreto123')
    await user.click(screen.getByRole('button', { name: 'Crear cuenta' }))

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'No pudimos crear tu cuenta. Inténtalo de nuevo.',
    )
    expect(screen.getByRole('button', { name: 'Crear cuenta' })).toBeEnabled()
  })
})
