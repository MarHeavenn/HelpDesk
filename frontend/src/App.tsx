import { BrowserRouter } from 'react-router-dom'

import { AuthProvider } from '@/context/AuthContext'
import SessionQueryClientProvider from '@/context/SessionQueryClientProvider'
import AppRoutes from '@/routes'

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <SessionQueryClientProvider>
          <AppRoutes />
        </SessionQueryClientProvider>
      </AuthProvider>
    </BrowserRouter>
  )
}
