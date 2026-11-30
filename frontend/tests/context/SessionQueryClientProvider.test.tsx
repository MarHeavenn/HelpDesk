import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'

import type { NotificationsApi } from '@/api/notifications.api'
import { AuthProvider, useAuth, type AuthApi } from '@/context/AuthContext'
import SessionQueryClientProvider from '@/context/SessionQueryClientProvider'
import { useNotifications } from '@/hooks/useNotifications'
import type { AuthUser } from '@/types/domain'
import { buildNotification, createNotificationsApi } from '../helpers/notificationFixtures'

const TECNICO: AuthUser = {
  id: 'u-tech',
  name: 'Tomás Técnico',
  email: 'tecnico@helpdesk.dev',
  role: 'tecnico',
}

const CLIENTE: AuthUser = {
  id: 'u-client',
  name: 'Carla Cliente',
  email: 'cliente@helpdesk.dev',
  role: 'cliente',
}

const AVISO_TECNICO = 'Aviso del técnico'
const AVISO_CLIENTE = 'Aviso del cliente'

type RenderedNotification = {
  role: string
  title: string | null
}

function Probe({
  api,
  onRender,
}: {
  api: NotificationsApi
  onRender: (entry: RenderedNotification) => void
}) {
  const { user } = useAuth()
  const query = useNotifications(api)
  const title = query.data?.[0]?.ticket.title ?? null

  onRender({ role: user?.role ?? 'anonymous', title })

  return <p data-testid="aviso">{title ?? 'sin avisos'}</p>
}

function Harness({
  techApi,
  clientApi,
  onRender,
}: {
  techApi: NotificationsApi
  clientApi: NotificationsApi
  onRender: (entry: RenderedNotification) => void
}) {
  const { user, login } = useAuth()
  const api = user?.role === 'cliente' ? clientApi : techApi

  return (
    <>
      <button type="button" onClick={() => void login(CLIENTE.email, 'Demo12345')}>
        cambiar a cliente
      </button>
      <Probe api={api} onRender={onRender} />
    </>
  )
}

describe('SessionQueryClientProvider', () => {
  it('descarta la caché al cambiar de cuenta sin mostrar avisos anteriores', async () => {
    localStorage.setItem('helpdesk.user', JSON.stringify(TECNICO))

    const current = { user: TECNICO }
    const authApi: AuthApi = {
      login: vi.fn(async () => {
        current.user = CLIENTE
        return CLIENTE
      }),
      me: vi.fn(async () => current.user),
      logout: vi.fn(async () => undefined),
    }
    const techApi = createNotificationsApi({
      list: vi.fn(async () => [
        buildNotification({
          id: 'aviso-tech',
          ticket: { id: 'ticket-tech', title: AVISO_TECNICO },
        }),
      ]),
    })
    const clientApi = createNotificationsApi({
      list: vi.fn(async () => [
        buildNotification({
          id: 'aviso-client',
          ticket: { id: 'ticket-client', title: AVISO_CLIENTE },
        }),
      ]),
    })
    const rendered: RenderedNotification[] = []

    render(
      <MemoryRouter>
        <AuthProvider api={authApi}>
          <SessionQueryClientProvider>
            <Harness
              techApi={techApi}
              clientApi={clientApi}
              onRender={(entry) => rendered.push(entry)}
            />
          </SessionQueryClientProvider>
        </AuthProvider>
      </MemoryRouter>,
    )

    await waitFor(() =>
      expect(screen.getByTestId('aviso')).toHaveTextContent(AVISO_TECNICO),
    )

    fireEvent.click(screen.getByRole('button', { name: /cambiar a cliente/i }))

    await waitFor(() => expect(authApi.login).toHaveBeenCalledTimes(1))
    await waitFor(() => expect(clientApi.list).toHaveBeenCalledTimes(1))
    await waitFor(() =>
      expect(screen.getByTestId('aviso')).toHaveTextContent(AVISO_CLIENTE),
    )

    expect(
      rendered.some(
        (entry) => entry.role === 'cliente' && entry.title === AVISO_TECNICO,
      ),
    ).toBe(false)
    expect(clientApi.list).toHaveBeenCalledTimes(1)
    expect(techApi.list).toHaveBeenCalledTimes(1)
  })
})
