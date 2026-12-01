import { useMemo, type ReactNode } from 'react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'

import { useAuth } from '@/context/AuthContext'

function createSessionQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: {
        refetchOnWindowFocus: false,
        retry: false,
      },
    },
  })
}

/**
 * Renueva la caché de consultas al cambiar de cuenta (RF-152).
 * Ninguna consulta puede servir datos de la sesión anterior: el proveedor
 * recibe un cliente nuevo en el mismo render en que cambia `user.id`.
 */
export default function SessionQueryClientProvider({
  children,
}: {
  children: ReactNode
}) {
  const { user } = useAuth()
  const sessionKey = user?.id ?? 'anonymous'
  const queryClient = useMemo(createSessionQueryClient, [sessionKey])

  // La clave fuerza un remontaje: los observers de React Query quedan ligados
  // al cliente con el que se crearon y no siguen un cambio de `client`.
  return (
    <QueryClientProvider key={sessionKey} client={queryClient}>
      {children}
    </QueryClientProvider>
  )
}
