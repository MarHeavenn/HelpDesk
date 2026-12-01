import { useQuery } from '@tanstack/react-query'
import { ticketsApi } from '@/api/tickets.api'
import ErrorState from '@/components/ui/ErrorState'
import PageHeader from '@/components/ui/PageHeader'

export default function SlaPage() {
  const policies = useQuery({
    queryKey: ['sla', 'policies'],
    queryFn: () => ticketsApi.getSlaPolicies(),
    retry: false,
  })
  return (
    <>
      <PageHeader title="SLA" subtitle="Plazos de resolución de la política general, por prioridad." />
      {policies.isPending && <p role="status">Cargando plazos…</p>}
      {policies.isError && (
        <ErrorState title="No se pudieron cargar los plazos" message="Vuelve a consultar la política de SLA."
          retryLabel="Reintentar" onRetry={() => void policies.refetch()} />
      )}
      {policies.isSuccess && (
        <dl className="divide-y rounded-xl border bg-white px-5">
          {policies.data.map(({ priority, hours }) => (
            <div key={priority} className="flex justify-between py-3">
              <dt>{priority}</dt><dd>{Math.round(hours * 60)} min</dd>
            </div>
          ))}
        </dl>
      )}
    </>
  )
}
