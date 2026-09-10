import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import {
  LayoutDashboard, Store, MessageCircle, Calculator, Store as MarketIcon,
  Award, AlertTriangle, ListChecks, FileText, User, Shield, LogOut, Menu, X,
} from 'lucide-react'
import { useState } from 'react'
import { useAuth } from '../context/AuthContext'
import { Spinner } from '../components/Spinner'

const navItems = [
  { to: '/', key: 'dashboard', icon: LayoutDashboard },
  { to: '/business', key: 'business', icon: Store },
  { to: '/financials', key: 'financials', icon: Calculator },
  { to: '/market', key: 'market', icon: MarketIcon },
  { to: '/schemes', key: 'schemes', icon: Award },
  { to: '/risks', key: 'risks', icon: AlertTriangle },
  { to: '/action-plan', key: 'action_plan', icon: ListChecks },
  { to: '/advisor', key: 'advisor', icon: MessageCircle },
  { to: '/reports', key: 'reports', icon: FileText },
  { to: '/profile', key: 'profile', icon: User },
]

const mobileItems = [
  { to: '/', key: 'dashboard', icon: LayoutDashboard },
  { to: '/financials', key: 'financials', icon: Calculator },
  { to: '/advisor', key: 'advisor', icon: MessageCircle },
  { to: '/schemes', key: 'schemes', icon: Award },
  { to: '/business', key: 'business', icon: Store },
]

export default function Layout() {
  const { t } = useTranslation()
  const { fullName, role, logout } = useAuth()
  const navigate = useNavigate()
  const [menuOpen, setMenuOpen] = useState(false)

  const doLogout = () => {
    logout()
    navigate('/login')
  }

  return (
    <div className="min-h-screen pb-20 md:pb-0 md:flex">
      {/* Desktop sidebar */}
      <aside className="hidden md:flex md:flex-col w-60 shrink-0 border-r border-stone-200 bg-white min-h-screen sticky top-0">
        <div className="p-4 border-b border-stone-100">
          <div className="text-lg font-bold text-primary-700">{t('app.name')}</div>
          <div className="text-xs text-stone-500">{t('app.tagline')}</div>
        </div>
        <nav className="flex-1 p-3 space-y-1">
          {navItems.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === '/'}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition ${
                  isActive ? 'bg-primary-50 text-primary-700' : 'text-stone-600 hover:bg-stone-100'
                }`
              }
            >
              <item.icon size={18} />
              {t(`nav.${item.key}`)}
            </NavLink>
          ))}
          {role === 'ADMIN' && (
            <NavLink
              to="/admin"
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition ${
                  isActive ? 'bg-amber-50 text-amber-700' : 'text-amber-600 hover:bg-amber-50'
                }`
              }
            >
              <Shield size={18} />
              {t('nav.admin')}
            </NavLink>
          )}
        </nav>
        <div className="p-3 border-t border-stone-100">
          <div className="mb-2 px-3 text-sm font-medium text-stone-700 truncate">{fullName}</div>
          <button onClick={doLogout} className="flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm text-stone-500 hover:bg-stone-100 w-full">
            <LogOut size={18} /> {t('nav.logout')}
          </button>
        </div>
      </aside>

      {/* Mobile header */}
      <div className="md:hidden">
        <header className="sticky top-0 z-30 flex items-center justify-between bg-white border-b border-stone-200 px-4 py-3">
          <div className="font-bold text-primary-700">{t('app.name')}</div>
          <button onClick={() => setMenuOpen(!menuOpen)} aria-label="Menu">
            {menuOpen ? <X size={22} /> : <Menu size={22} />}
          </button>
        </header>
        {menuOpen && (
          <div className="fixed inset-0 z-40 bg-black/30" onClick={() => setMenuOpen(false)}>
            <div className="absolute right-0 top-0 h-full w-64 bg-white p-4 shadow-xl" onClick={(e) => e.stopPropagation()}>
              <div className="mb-3 text-sm font-semibold text-stone-700">{fullName}</div>
              <nav className="space-y-1">
                {navItems.map((item) => (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    end={item.to === '/'}
                    onClick={() => setMenuOpen(false)}
                    className={({ isActive }) =>
                      `flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm ${
                        isActive ? 'bg-primary-50 text-primary-700' : 'text-stone-600'
                      }`
                    }
                  >
                    <item.icon size={18} /> {t(`nav.${item.key}`)}
                  </NavLink>
                ))}
                {role === 'ADMIN' && (
                  <NavLink to="/admin" onClick={() => setMenuOpen(false)} className="flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm text-amber-600">
                    <Shield size={18} /> {t('nav.admin')}
                  </NavLink>
                )}
                <button onClick={doLogout} className="flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-sm text-stone-500">
                  <LogOut size={18} /> {t('nav.logout')}
                </button>
              </nav>
            </div>
          </div>
        )}
      </div>

      {/* Content */}
      <main className="flex-1 min-w-0 px-4 py-5 md:px-8">
        <Outlet />
      </main>

      {/* Mobile bottom nav */}
      <nav className="md:hidden fixed bottom-0 inset-x-0 z-30 flex justify-around bg-white border-t border-stone-200 py-2">
        {mobileItems.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.to === '/'}
            className={({ isActive }) =>
              `flex flex-col items-center gap-0.5 px-2 py-1 text-[10px] ${
                isActive ? 'text-primary-600 font-semibold' : 'text-stone-400'
              }`
            }
          >
            <item.icon size={20} />
            {t(`nav.${item.key}`)}
          </NavLink>
        ))}
      </nav>
    </div>
  )
}
