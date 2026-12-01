import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import SlaPage from '@/pages/SlaPage'

const targets = { Crítica: 2, Alta: 4, Media: 12, Baja: 24 }
const rows = Object.entries(targets).map(([priority, hours]) => ({ priority, hours }))

async function edit() {
  const http = vi.fn().mockResolvedValueOnce(Response.json(rows))
  vi.stubGlobal('fetch', http)
  render(<QueryClientProvider client={new QueryClient()}><SlaPage /></QueryClientProvider>)
  fireEvent.click(await screen.findByRole('button', { name: 'Editar plazos' }))
  return { http, critical: screen.getByRole('spinbutton', { name: /Crítica/ }) }
}

afterEach(() => vi.unstubAllGlobals())

describe('política general de SLA', () => {
  it('permite cancelar o corregir un plazo inferior a un minuto sin escribir', async () => {
    const { critical, http } = await edit()
    fireEvent.change(critical, { target: { value: '0.001' } })
    fireEvent.click(screen.getByRole('button', { name: 'Guardar cambios' }))
    expect(screen.getByRole('alert')).toHaveTextContent('Crítica')
    fireEvent.click(screen.getByRole('button', { name: 'Cancelar' }))
    expect(screen.getByText('2 horas')).toBeVisible()
    expect(http).toHaveBeenCalledTimes(1)
  })

  it('conserva el borrador si falla y muestra el tiempo confirmado al reintentar', async () => {
    const { critical, http } = await edit()
    http.mockResolvedValueOnce(Response.json({}, { status: 503 }))
    fireEvent.change(critical, { target: { value: '0.02' } })
    fireEvent.click(screen.getByRole('button', { name: 'Guardar cambios' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('No se pudieron guardar')
    expect(critical).toHaveValue(0.02)
    http.mockResolvedValueOnce(Response.json([{ priority: 'Crítica', hours: 1 / 60 }, ...rows.slice(1)]))
    fireEvent.click(screen.getByRole('button', { name: 'Guardar cambios' }))
    expect(await screen.findByText('1 minuto')).toBeVisible()
    expect(screen.getByRole('status')).toHaveTextContent('actualizados')
    expect(http).toHaveBeenLastCalledWith(expect.stringMatching(/\/api\/sla\/policies$/), expect.objectContaining({
      method: 'PUT', body: JSON.stringify({ ...targets, Crítica: 0.02 }),
    }))
  })
})
