import { useQuery } from '@tanstack/react-query'
import { companiesApi, type UnassignedAccount } from '@/api/companies.api'
import { request } from '@/api/httpClient'
import ErrorState from '@/components/ui/ErrorState'
import PageHeader from '@/components/ui/PageHeader'
import { isMissingOwnCompany } from '@/hooks/useCompanies'

async function loadDirectory() {
  try {
    const users = await request<UnassignedAccount[]>('/api/users')
    return { users, scope: 'Usuarios de tu empresa' }
  } catch (error) {
    if (!isMissingOwnCompany(error)) throw error
    const users = await companiesApi.listUnassigned()
    return { users, scope: 'Cuentas sin empresa disponibles para asociar' }
  }
}

const statusLabels: Record<string, string> = {
  active: 'Activo',
  deactivated: 'Desactivado',
  invited: 'Invitado',
}

export default function UsersPage() {
  const directory = useQuery({ queryKey: ['users', 'directory'], queryFn: loadDirectory, retry: false })
  return (
    <>
      <PageHeader title="Usuarios" subtitle={directory.data?.scope} />
      {directory.isPending && <p role="status">Cargando usuarios…</p>}
      {directory.isError && (
        <ErrorState title="No se pudieron cargar los usuarios" message="Vuelve a consultar el directorio."
          retryLabel="Reintentar" onRetry={() => void directory.refetch()} />
      )}
      {directory.isSuccess && (directory.data.users.length === 0
        ? <p>No hay usuarios en este listado.</p>
        : <ul className="divide-y rounded-xl border bg-white px-5">
            {directory.data.users.map(account => (
              <li key={account.id} className="py-3">
                <strong>{account.name}</strong> · {account.email}
                <p className="text-sm capitalize">{account.role} · {statusLabels[account.status] ?? account.status}</p>
              </li>
            ))}
          </ul>)}
    </>
  )
}
