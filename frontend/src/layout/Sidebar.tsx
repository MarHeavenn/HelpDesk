import {
  Bell,
  Building2,
  Gauge,
  LayoutDashboard,
  ListChecks,
  PlusCircle,
  Ticket,
  UserRound,
  Users,
  Wrench,
  type LucideIcon,
} from 'lucide-react'
import { Link, NavLink } from 'react-router-dom'

import logo from '@/assets/logo.png'
import { usePlatformAdmin } from '@/hooks/useCompanies'
import { firstAllowedRoute, navItems, type NavIcon, type NavItem } from '@/lib/permissions'
import { strings } from '@/lib/strings'
import type { Rol } from '@/types/domain'

const ICONS: Record<NavIcon, LucideIcon> = {
  dashboard: LayoutDashboard,
  tickets: Ticket,
  'my-tickets': ListChecks,
  'create-ticket': PlusCircle,
  technicians: Wrench,
  sla: Gauge,
  users: Users,
  companies: Building2,
  notifications: Bell,
  account: UserRound,
}

function SidebarLink({ item, onNavigate }: { item: NavItem; onNavigate?: () => void }) {
  const Icon = ICONS[item.icon]

  return (
    <NavLink
      to={item.to}
      end={item.to === '/'}
      onClick={onNavigate}
      className={({ isActive }) =>
        [
          'group relative flex items-center gap-3 rounded-lg px-3 py-2 text-sm transition',
          isActive
            ? 'bg-white/15 font-semibold text-white'
            : 'text-slate-300 hover:bg-white/10 hover:text-white',
        ].join(' ')
      }
    >
      {({ isActive }) => (
        <>
          {isActive ? (
            <span
              aria-hidden="true"
              className="absolute inset-y-1.5 left-0 w-1 rounded-full bg-sky-300"
            />
          ) : null}
          <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{item.label}</span>
        </>
      )}
    </NavLink>
  )
}

/**
 * Contenido compartido de la barra lateral: lo usan la versión fija de
 * escritorio y el panel deslizante móvil (RF-70, RF-71, RF-74).
 */
export function SidebarContent({
  role,
  onNavigate,
}: {
  role: Rol
  onNavigate?: () => void
}) {
  const platformAdmin = usePlatformAdmin()
  const items = navItems(role, platformAdmin)
  const mainItems = items.filter((item) => item.to !== '/cuenta/perfil')
  const bottomItems = items.filter((item) => item.to === '/cuenta/perfil')

  return (
    <div className="flex h-full flex-col bg-[#0a1a4d]/80 backdrop-blur-md">
      <div className="flex h-16 items-center border-b border-white/10 px-5">
        <Link
          to={firstAllowedRoute(role)}
          onClick={onNavigate}
          className="flex items-center gap-2 rounded-lg focus:outline-none focus-visible:ring-2 focus-visible:ring-primary/40"
        >
          <img src={logo} alt="" aria-hidden="true" className="h-9 w-auto" />
          <span className="text-lg font-semibold tracking-tight text-white">
            {strings.app.name}
          </span>
        </Link>
      </div>

      <div className="px-4 py-4">
        <div className="flex items-center gap-2 rounded-xl border border-white/10 bg-white/10 p-3">
          <Building2 className="h-4 w-4 shrink-0 text-slate-300" aria-hidden="true" />
          <div className="min-w-0">
            <p className="truncate text-sm font-semibold text-white">
              {strings.shell.workspace}
            </p>
            <p className="truncate text-xs text-slate-300">
              {strings.shell.workspacePlan}
            </p>
          </div>
        </div>
      </div>

      <nav
        aria-label="Navegación principal"
        className="flex-1 space-y-1 overflow-y-auto px-3 py-2"
      >
        {mainItems.map((item) => (
          <SidebarLink key={item.to} item={item} onNavigate={onNavigate} />
        ))}

        {bottomItems.length > 0 ? (
          <>
            <div className="my-3 border-t border-white/10" />
            {bottomItems.map((item) => (
              <SidebarLink key={item.to} item={item} onNavigate={onNavigate} />
            ))}
          </>
        ) : null}
      </nav>

      <p className="border-t border-white/10 px-5 py-4 text-xs text-slate-400">
        {strings.app.name} {strings.app.version} · {strings.app.prototype}
      </p>
    </div>
  )
}

/** Barra lateral fija del armazón en anchos de escritorio (RF-70, RF-74). */
export default function Sidebar({ role }: { role: Rol }) {
  return (
    <aside className="hidden w-64 shrink-0 border-r border-white/10 lg:sticky lg:top-0 lg:flex lg:h-screen lg:flex-col">
      <SidebarContent role={role} />
    </aside>
  )
}
