import { Link, Navigate, Outlet, Route, Routes, useLocation } from 'react-router-dom'

import { useAuth } from '@/context/AuthContext'
import AppShell from '@/layout/AppShell'
import { usePlatformAdmin } from '@/hooks/useCompanies'
import {
  APP_ROUTES,
  canView,
  firstAllowedRoute,
  isHiddenForPlatformAdmin,
} from '@/lib/permissions'
import { strings } from '@/lib/strings'
import CreateTicketPage from '@/pages/CreateTicketPage'
import CompaniesPage from '@/pages/CompaniesPage'
import DashboardPage from '@/pages/DashboardPage'
import LoginPage from '@/pages/LoginPage'
import RegisterPage from '@/pages/RegisterPage'
import NotFoundPage from '@/pages/NotFoundPage'
import MyTicketsPage from '@/pages/MyTicketsPage'
import NotificationsPage from '@/pages/NotificationsPage'
import SlaPage from '@/pages/SlaPage'
import UsersPage from '@/pages/UsersPage'
import EmptyState from '@/components/ui/EmptyState'
import ErrorState from '@/components/ui/ErrorState'
import { isMissingOwnCompany, useMyCompany } from '@/hooks/useCompanies'
import ProfilePage from '@/pages/ProfilePage'
import TicketsPage from '@/pages/TicketsPage'
import TechniciansPage from '@/pages/TechniciansPage'
import type { Rol } from '@/types/domain'

const STAFF_ROLES: readonly Rol[] = ['administrador', 'supervisor', 'tecnico']
const CREATE_TICKET_ROLES: readonly Rol[] = ['administrador', 'cliente']

function SessionLoading() {
  return (
    <main className="flex min-h-screen items-center justify-center bg-slate-50 px-4">
      <p role="status" className="text-sm text-slate-600">
        {strings.auth.checkingSession}
      </p>
    </main>
  )
}

function SessionError({ onRetry }: { onRetry: () => void }) {
  return (
    <main className="flex min-h-screen items-center justify-center bg-slate-50 px-4">
      <div className="w-full max-w-sm space-y-3 rounded-2xl border border-slate-200 bg-white p-6 text-center shadow-sm">
        <p role="alert" className="text-sm text-red-700">
          {strings.auth.sessionError}
        </p>
        <button
          type="button"
          onClick={onRetry}
          className="rounded-lg bg-primary px-3 py-2 text-sm font-semibold text-white hover:bg-primary-hover"
        >
          {strings.common.retry}
        </button>
        <Link
          to="/login"
          className="block text-sm font-semibold text-primary underline-offset-4 hover:underline"
        >
          {strings.auth.title}
        </Link>
      </div>
    </main>
  )
}

/** Exige sesión; conserva la sesión local ante errores de red (RF-69, RF-80). */
export function RequireAuth() {
  const { user, status, refresh } = useAuth()
  const location = useLocation()

  if (status === 'loading') return <SessionLoading />
  if (status === 'error' && !user) {
    return <SessionError onRetry={() => void refresh()} />
  }
  if (!user) {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />
  }
  return <Outlet />
}

/** Exige un rol; si no lo tiene, vuelve a su primera ruta con aviso (RF-71). */
export function RequireRole({ allow }: { allow: readonly Rol[] }) {
  const { user } = useAuth()

  if (!user) return <Navigate to="/login" replace />
  if (!allow.includes(user.role)) {
    return (
      <Navigate
        to={firstAllowedRoute(user.role)}
        replace
        state={{ denied: true }}
      />
    )
  }
  return <Outlet />
}

/** Aplica la matriz de navegación también a las rutas existentes no agrupadas. */
export function RequireRoutePermission() {
  const { user } = useAuth()
  const location = useLocation()
  const platformAdmin = usePlatformAdmin()

  if (!user) return <Navigate to="/login" replace />

  if (platformAdmin && isHiddenForPlatformAdmin(location.pathname)) {
    return <Navigate to="/empresas" replace state={{ denied: true }} />
  }

  const isKnownRoute = APP_ROUTES.some(
    (route) =>
      route === location.pathname ||
      (route !== '/' && location.pathname.startsWith(`${route}/`)),
  )
  if (isKnownRoute && !canView(user.role, location.pathname)) {
    return (
      <Navigate
        to={firstAllowedRoute(user.role)}
        replace
        state={{ denied: true }}
      />
    )
  }
  return <Outlet />
}

function AdminTicketScope() {
  const company = useMyCompany()
  if (company.isPending) return <p role="status">Consultando empresa…</p>
  if (isMissingOwnCompany(company.error)) {
    return <EmptyState title="Los tickets pertenecen a una empresa"
      message="Esta cuenta administra la plataforma. Para consultar o crear tickets, inicia sesión con una cuenta de empresa."
      action={<Link className="text-primary underline" to="/empresas">Ir a Empresas</Link>} />
  }
  if (company.isError) {
    return <ErrorState title="No se pudo consultar tu empresa" message="Inténtalo de nuevo."
      retryLabel={strings.common.retry} onRetry={() => void company.refetch()} />
  }
  return <Outlet />
}

function TicketScope() {
  const { user } = useAuth()
  return user?.role === 'administrador' ? <AdminTicketScope /> : <Outlet />
}

export default function AppRoutes() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />

      <Route element={<RequireAuth />}>
        <Route element={<AppShell />}>
          <Route element={<RequireRoutePermission />}>
            <Route element={<RequireRole allow={STAFF_ROLES} />}>
            <Route path="/" element={<DashboardPage />} />
          </Route>

          <Route element={<TicketScope />}>
            <Route element={<RequireRole allow={STAFF_ROLES} />}>
              <Route path="/tickets" element={<TicketsPage />} />
            </Route>
            <Route path="/mis-tickets" element={<MyTicketsPage />} />
            <Route element={<RequireRole allow={CREATE_TICKET_ROLES} />}>
              <Route path="/tickets/nuevo" element={<CreateTicketPage />} />
            </Route>
          </Route>

            <Route element={<RequireRole allow={['administrador', 'supervisor']} />}>
            <Route
              path="/tecnicos"
              element={<TechniciansPage />}
            />
            <Route
              path="/sla"
               element={<SlaPage />}
            />
            <Route
              path="/usuarios"
              element={<UsersPage />}
            />
            </Route>

            {/* RF-138: la sección tiene guarda propia de administrador; el
                resto de roles salen por RequireRoutePermission a su ruta. */}
            <Route element={<RequireRole allow={['administrador']} />}>
              <Route path="/empresas" element={<CompaniesPage />} />
            </Route>

            <Route path="/notificaciones" element={<NotificationsPage />} />
            <Route path="/cuenta" element={<Navigate to="/cuenta/perfil" replace />} />
            <Route path="/cuenta/perfil" element={<ProfilePage />} />
            <Route path="*" element={<NotFoundPage />} />
          </Route>
        </Route>
      </Route>
    </Routes>
  )
}
