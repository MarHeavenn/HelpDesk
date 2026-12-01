import { useState, type ReactNode } from 'react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'

import { useAuth } from '@/context/AuthContext'

function SessionClient({ children }: { children: ReactNode }) {
  const [client] = useState(() => new QueryClient({
    defaultOptions: { queries: { refetchOnWindowFocus: false, retry: false } },
  }))
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>
}

export function SessionQueryProvider({ children }: { children: ReactNode }) {
  const { status, user } = useAuth()
  const sessionKey = status === 'authenticated' && user ? `user:${user.id}` : 'anonymous'
  return <SessionClient key={sessionKey}>{children}</SessionClient>
}
