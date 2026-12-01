import { act, cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, expect, it, vi } from 'vitest'

import { AuthProvider, useAuth, type AuthApi } from '@/context/AuthContext'
import { SessionQueryProvider } from '@/context/SessionQueryProvider'
import { useNotifications } from '@/hooks/useNotifications'
import { buildNotification, createNotificationsApi } from '../helpers/notificationFixtures'
import type { AuthUser } from '@/types/domain'

const tech: AuthUser = { id: 'tech', role: 'tecnico', name: 'Técnico', email: 'tech@example.com' }
const client: AuthUser = { id: 'client', role: 'cliente', name: 'Cliente', email: 'client@example.com' }

function deferred<T>() {
  let resolve!: (value: T) => void
  const promise = new Promise<T>((done) => { resolve = done })
  return { promise, resolve }
}

afterEach(() => {
  cleanup()
  localStorage.clear()
})

it('nunca muestra la caché del técnico al entrar como cliente, incluso con petición tardía', async () => {
  const clientReply = deferred<ReturnType<typeof buildNotification>[]>()
  const lateTechReply = deferred<ReturnType<typeof buildNotification>[]>()
  let calls = 0
  const notifications = createNotificationsApi({
    list: vi.fn(() => {
      calls += 1
      if (calls === 1) return Promise.resolve([buildNotification({ ticket: { id: '1', title: 'Privado técnico' } })])
      if (calls === 2) return lateTechReply.promise
      return clientReply.promise
    }),
  })
  const api: AuthApi = {
    me: vi.fn(async () => tech),
    login: vi.fn(async () => client),
    logout: vi.fn(async () => undefined),
  }

  function View() {
    const { status, user, login, logout } = useAuth()
    return (
      <>
        <span>{status === 'authenticated' ? user?.name : status}</span>
        <button onClick={() => void logout()}>Salir</button>
        <button onClick={() => void login(client.email, 'test')}>Entrar cliente</button>
        {status === 'authenticated' && <Notifications />}
      </>
    )
  }

  function Notifications() {
    const query = useNotifications(notifications)
    return (
      <>
        <button onClick={() => void query.refetch()}>Refrescar</button>
        {query.data?.map((item) => (
          <p key={item.id}>{item.ticket.title}</p>
        ))}
      </>
    )
  }

  const user = userEvent.setup()
  render(<AuthProvider api={api}><SessionQueryProvider><View /></SessionQueryProvider></AuthProvider>)
  expect(await screen.findByText('Privado técnico')).toBeInTheDocument()
  await user.click(screen.getByRole('button', { name: 'Refrescar' }))
  await user.click(screen.getByRole('button', { name: 'Salir' }))
  await user.click(screen.getByRole('button', { name: 'Entrar cliente' }))
  expect(await screen.findByText('Cliente')).toBeInTheDocument()
  expect(screen.queryByText('Privado técnico')).not.toBeInTheDocument()
  await act(async () => lateTechReply.resolve([buildNotification({ ticket: { id: '2', title: 'Respuesta anterior' } })]))
  expect(screen.queryByText('Respuesta anterior')).not.toBeInTheDocument()
  await act(async () => clientReply.resolve([buildNotification({ ticket: { id: '3', title: 'Aviso cliente' } })]))
  expect(await screen.findByText('Aviso cliente')).toBeInTheDocument()
})
