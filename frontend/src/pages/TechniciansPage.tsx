import { useState } from 'react'
import { ArrowRight, Search } from 'lucide-react'
import { Link } from 'react-router-dom'
import Avatar from '@/components/ui/Avatar'
import ErrorState from '@/components/ui/ErrorState'
import EmptyState from '@/components/ui/EmptyState'
import PageHeader from '@/components/ui/PageHeader'
import type { TechniciansApi } from '@/api/technicians.api'
import { useTechnicians } from '@/hooks/useTechnicians'
import { strings } from '@/lib/strings'

export default function TechniciansPage({ api }: { api?: TechniciansApi }) {
  const query = useTechnicians(api)
  const [search, setSearch] = useState('')
  const team = query.data ?? []
  const term = search.trim().toLocaleLowerCase('es')
  const matches = team
    .filter(({ name }) => name.toLocaleLowerCase('es').includes(term))
    .sort((a, b) => a.name.localeCompare(b.name, 'es'))

  return (
    <>
      <PageHeader title={strings.technicians.title}
        subtitle="Encuentra a un integrante del equipo de soporte y consulta los tickets que tiene asignados." />
      {query.isPending ? (
        <p role="status">{strings.technicians.loading}</p>
      ) : null}
      {query.isError ? (
        <ErrorState
          title={strings.technicians.errorTitle}
          message={strings.technicians.errorBody}
          retryLabel={strings.common.retry}
          onRetry={() => void query.refetch()}
        />
      ) : null}
      {query.data?.length === 0 ? (
        <EmptyState
          title={strings.technicians.emptyTitle}
          message={strings.technicians.emptyBody}
        />
      ) : null}
      {query.isSuccess && team.length > 0 ? (
        <section className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
          <header className="flex flex-col gap-4 border-b border-slate-200 p-5 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <h2 className="font-semibold text-slate-900">Directorio del equipo</h2>
              <p className="text-sm text-slate-600">{team.length} {team.length === 1 ? 'técnico registrado' : 'técnicos registrados'}</p>
            </div>
            <label className="flex items-center gap-2 rounded-lg border border-slate-300 px-3 py-2 text-slate-500 focus-within:ring-2 focus-within:ring-primary">
              <Search size={16} aria-hidden="true" />
              <span className="sr-only">Buscar por nombre</span>
              <input type="search" placeholder="Buscar por nombre" value={search}
                onChange={e => setSearch(e.target.value)}
                className="w-full min-w-0 text-sm text-slate-900 outline-none" />
            </label>
          </header>
          {matches.length > 0 ? (
            <ul className="grid gap-4 p-5 md:grid-cols-2 xl:grid-cols-3">
              {matches.map(({ id, name }) => (
                <li key={id} className="flex flex-col justify-between rounded-xl border border-slate-200">
                  <div className="flex items-center gap-3 p-4">
                    <Avatar name={name} />
                    <div className="min-w-0">
                      <h3 className="break-words font-semibold text-slate-900">{name}</h3>
                      <p className="text-sm text-slate-500">Soporte técnico</p>
                    </div>
                  </div>
                  <Link to={`/tickets?${new URLSearchParams({ assignee: id })}`}
                    aria-label={`Ver tickets de ${name}`}
                    className="flex items-center justify-between rounded-b-xl border-t border-slate-100 bg-slate-50 px-4 py-3 text-sm font-semibold text-primary hover:bg-primary-soft">
                    Ver tickets asignados <ArrowRight size={16} aria-hidden="true" />
                  </Link>
                </li>
              ))}
            </ul>
          ) : (
            <EmptyState title="Sin coincidencias" message="Prueba con otro nombre o vuelve a ver todo el equipo."
              action={<button type="button" className="font-semibold text-primary" onClick={() => setSearch('')}>Limpiar búsqueda</button>} />
          )}
        </section>
      ) : null}
    </>
  )
}
