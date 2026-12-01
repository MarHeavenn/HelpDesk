import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'

import TechniciansPage from '@/pages/TechniciansPage'
import type { TechniciansApi } from '@/api/technicians.api'

function renderPage(api: TechniciansApi) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, gcTime: 0 } },
  })
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter><TechniciansPage api={api} /></MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('directorio de técnicos', () => {
  it('localiza por nombre y abre el filtro por ID aun con nombres repetidos', async () => {
    renderPage({ list: async () => [
      { id: 'z', name: 'Zora' }, { id: '1', name: 'Ana' }, { id: '2', name: 'Ana' },
    ] })
    const search = await screen.findByRole('searchbox', { name: 'Buscar por nombre' })
    expect(screen.getAllByRole('link')[0]).toHaveTextContent('Ver tickets asignados')
    fireEvent.change(search, { target: { value: 'ANA' } })
    expect(screen.queryByText('Zora')).not.toBeInTheDocument()
    const links = screen.getAllByRole('link', { name: 'Ver tickets de Ana' })
    expect(links.map(link => link.getAttribute('href'))).toEqual(['/tickets?assignee=1', '/tickets?assignee=2'])
    fireEvent.change(search, { target: { value: 'ausente' } })
    expect(screen.getByText('Sin coincidencias')).toBeVisible()
    fireEvent.click(screen.getByRole('button', { name: 'Limpiar búsqueda' }))
    expect(screen.getByText('Zora')).toBeVisible()
  })

  it('muestra el mensaje contractual cuando la API devuelve []', async () => {
    const api: TechniciansApi = {
      list: vi.fn(async () => []),
    }

    renderPage(api)

    expect(
      await screen.findByRole('heading', { name: 'Técnicos' }),
    ).toBeInTheDocument()
    expect(await screen.findByText('Aún no hay técnicos')).toBeInTheDocument()
    expect(api.list).toHaveBeenCalledOnce()
  })
})
