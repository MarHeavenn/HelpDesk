import { BrowserRouter } from 'react-router-dom'

import { AuthProvider } from '@/context/AuthContext'
import { SessionQueryProvider } from '@/context/SessionQueryProvider'
import SessionQueryClientProvider from '@/context/SessionQueryClientProvider'
import AppRoutes from '@/routes'

export default function App() {
  return (
    <AuthProvider>
      <SessionQueryProvider>
        <BrowserRouter>
          <AppRoutes />
        </BrowserRouter>
      </SessionQueryProvider>
    </AuthProvider>
    <BrowserRouter>
      <AuthProvider>
        <SessionQueryClientProvider>
          <AppRoutes />
        </SessionQueryClientProvider>
      </AuthProvider>
    </BrowserRouter>
  )
}
