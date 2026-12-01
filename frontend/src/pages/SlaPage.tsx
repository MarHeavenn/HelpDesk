import { useState, type FormEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Clock3, Pencil } from 'lucide-react'
import { ticketsApi } from '@/api/tickets.api'
import { PriorityBadge } from '@/components/ui/Badges'
import ErrorState from '@/components/ui/ErrorState'
import PageHeader from '@/components/ui/PageHeader'
import { formatTargetMinutes } from '@/lib/tickets'
import { PRIORITIES } from '@/types/ticket'

const policyKey = ['sla', 'policies'] as const

export default function SlaPage() {
  const client = useQueryClient()
  const [draft, setDraft] = useState<Record<string, string> | null>(null)
  const [validation, setValidation] = useState('')
  const policies = useQuery({
    queryKey: policyKey,
    queryFn: () => ticketsApi.getSlaPolicies(),
    retry: false,
  })
  const save = useMutation({
    mutationFn: ticketsApi.replaceSlaPolicies,
    onSuccess: (confirmed) => {
      client.setQueryData(policyKey, confirmed)
      setDraft(null)
      void client.invalidateQueries({ queryKey: ['tickets'] })
      void client.invalidateQueries({ queryKey: ['dashboard'] })
    },
  })

  function startEditing() {
    setDraft(Object.fromEntries((policies.data ?? []).map(({ priority, hours }) => [priority, String(hours)])))
    setValidation('')
    save.reset()
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!draft || save.isPending) return
    const hours: Record<string, number> = {}
    for (const priority of PRIORITIES) {
      const value = Number(draft[priority])
      if (!Number.isFinite(value) || Math.round(value * 60) < 1) {
        setValidation(`${priority}: introduce un plazo que equivalga al menos a un minuto tras el redondeo.`)
        return
      }
      hours[priority] = value
    }
    setValidation('')
    save.mutate(hours)
  }

  return (
    <>
      <PageHeader title="SLA" subtitle="Acuerdos de nivel de servicio · Configuración de plazos" />
      {policies.isPending && <p role="status">Cargando plazos…</p>}
      {policies.isError && !draft && (
        <ErrorState title="No se pudieron cargar los plazos" message="Vuelve a consultar la política de SLA."
          retryLabel="Reintentar" onRetry={() => void policies.refetch()} />
      )}
      {(policies.isSuccess || draft) && (
        <section className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
          <header className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-200 p-5">
            <div className="flex items-center gap-3">
              <Clock3 aria-hidden="true" className="h-10 w-10 shrink-0 rounded-xl bg-primary-soft p-2 text-primary" />
              <div>
                <h2 className="font-semibold text-slate-900">Política general</h2>
                <p className="text-sm text-slate-600">Tiempo objetivo para resolver un ticket según su prioridad.</p>
              </div>
            </div>
            {!draft && <button type="button" onClick={startEditing}
              className="inline-flex items-center gap-2 rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-white">
              <Pencil size={15} aria-hidden="true" /> Editar plazos
            </button>}
          </header>
          {draft ? (
            <form onSubmit={submit} className="space-y-5 p-5">
              <p className="text-sm text-slate-600">Introduce los plazos en horas. Por ejemplo, 0,5 equivale a 30 minutos. Las cuatro prioridades se guardan juntas.</p>
              <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
                {PRIORITIES.map(priority => (
                  <label key={priority} className="space-y-2 rounded-lg border border-slate-200 p-4">
                    <PriorityBadge priority={priority} />
                    <span className="block text-sm text-slate-600">Plazo en horas</span>
                    <input type="number" step="any" required disabled={save.isPending}
                      value={draft[priority] ?? ''}
                      onChange={e => {
                        setDraft({ ...draft, [priority]: e.target.value })
                        setValidation('')
                        save.reset()
                      }}
                      className="w-full rounded-lg border border-slate-300 px-3 py-2" />
                  </label>
                ))}
              </div>
              {validation && <p role="alert" className="text-sm text-red-700">{validation}</p>}
              {save.isError && <p role="alert" className="text-sm text-red-700">No se pudieron guardar los plazos. Revisa los valores y vuelve a intentarlo.</p>}
              <div className="flex flex-wrap justify-end gap-3">
                <button type="button" disabled={save.isPending} onClick={() => setDraft(null)}
                  className="rounded-lg border px-4 py-2 text-sm font-semibold">Cancelar</button>
                <button disabled={save.isPending} className="rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-white disabled:opacity-50">
                  {save.isPending ? 'Guardando…' : 'Guardar cambios'}
                </button>
              </div>
            </form>
          ) : (
            <dl className="grid gap-3 p-5 sm:grid-cols-2 xl:grid-cols-4">
              {policies.data?.map(({ priority, hours }) => (
                <div key={priority} className="rounded-lg border border-slate-200 bg-slate-50 p-4">
                  <dt><PriorityBadge priority={priority} /></dt>
                  <dd className="mt-4 text-2xl font-semibold text-slate-900">{formatTargetMinutes(Math.round(hours * 60))}</dd>
                </div>
              ))}
            </dl>
          )}
          {save.isSuccess && <p role="status" className="border-t bg-emerald-50 px-5 py-3 text-sm text-emerald-800">Plazos de resolución actualizados.</p>}
        </section>
      )}
    </>
  )
}
