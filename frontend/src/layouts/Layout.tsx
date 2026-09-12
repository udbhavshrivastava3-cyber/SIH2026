import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import {
  LayoutDashboard, Store, MessageCircle, Calculator, Store as MarketIcon,
  Award, AlertTriangle, ListChecks, FileText, User, Shield, LogOut, Menu, X,
  Sun, Moon, Languages,
} from 'lucide-react'
import { useEffect, useState } from 'react'
import { useAuth } from '../context/AuthContext'
import { Spinner } from '../components/Spinner'
import { setLanguage, getLanguage, Lang } from '../i18n'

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

const navLinkClass = ({ isActive }: { isActive: boolean }) =>
  `group flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-all duration-200 ${
    isActive
      ? 'bg-primary-500/12 text-primary-700 dark:text-primary-300 shadow-[inset_0_0_0_1px_oklch(0.53_0.14_155/0.14)]'
      : 'text-muted-foreground hover:bg-muted hover:text-foreground'
  }`

export default function Layout() {
  const { t } = useTranslation()
  const { fullName, role, logout } = useAuth()
  const navigate = useNavigate()
  const [menuOpen, setMenuOpen] = useState(false)
  const [dark, setDark] = useState(() => localStorage.getItem('gum_theme') === 'dark')
  const [lang, setLang] = useState<Lang>(getLanguage())

  useEffect(() => {
    document.documentElement.classList.toggle('dark', dark)
    localStorage.setItem('gum_theme', dark ? 'dark' : 'light')
  }, [dark])

  const cycleLang = () => {
    const order: Lang[] = ['en', 'hi', 'hinglish']
    const next = order[(order.indexOf(lang) + 1) % order.length]
    setLang(next)
    setLanguage(next)
  }

  const doLogout = () => {
    logout()
    navigate('/login')
  }

  return (
    <div className="min-h-screen pb-20 md:pb-0 md:flex">
      {/* Desktop sidebar */}
      <aside className="glass hidden md:flex md:flex-col w-64 shrink-0 border-r min-h-screen sticky top-0">
        <div className="flex items-center gap-3 p-4 border-b">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-primary-600 to-emerald-600 text-white shadow-lg shadow-primary-600/25">
            <Store size={20} />
          </div>
          <div>
            <div className="text-base font-bold leading-tight text-primary-700 dark:text-primary-300">{t('app.name')}</div>
            <div className="text-xs text-muted-foreground">{t('app.tagline')}</div>
          </div>
        </div>
        <nav className="flex-1 space-y-1 overflow-y-auto p-3">
          {navItems.map((item) => (
            <NavLink key={item.to} to={item.to} end={item.to === '/'} className={navLinkClass}>
              <item.icon size={18} className="shrink-0" />
              <span className="truncate">{t(`nav.${item.key}`)}</span>
            </NavLink>
          ))}
          {role === 'ADMIN' && (
            <NavLink to="/admin" className={({ isActive }) =>
              `group flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-all duration-200 ${
                isActive
                  ? 'bg-saffron-500/15 text-amber-700 dark:text-saffron-400 shadow-[inset_0_0_0_1px_oklch(0.78_0.13_75/0.2)]'
                  : 'text-amber-600 hover:bg-saffron-500/10'
              }`}>
              <Shield size={18} className="shrink-0" />
              <span className="truncate">{t('nav.admin')}</span>
            </NavLink>
          )}
        </nav>
        <div className="space-y-2 border-t p-3">
          <div className="flex items-center gap-2">
            <button
              onClick={() => setDark(!dark)}
              className="icon-tile border bg-card text-muted-foreground transition hover:text-foreground"
              aria-label="Toggle dark mode"
              title="Toggle dark mode"
            >
              {dark ? <Sun size={18} /> : <Moon size={18} />}
            </button>
            <button
              onClick={cycleLang}
              className="icon-tile flex-1 border bg-card text-xs font-semibold text-muted-foreground transition hover:text-foreground"
              aria-label="Change language"
              title="English / हिन्दी / Hinglish"
            >
              <Languages size={16} className="mr-1.5" />
              {lang === 'en' ? 'EN' : lang === 'hi' ? 'हिं' : 'Hinglish'}
            </button>
          </div>
          <div className="flex items-center gap-2 rounded-xl border bg-card px-3 py-2">
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-primary-500 to-emerald-500 text-xs font-bold text-white">
              {(fullName || 'U').split(' ').map((w) => w[0]).slice(0, 2).join('')}
            </div>
            <div className="min-w-0 flex-1">
              <div className="truncate text-sm font-semibold">{fullName}</div>
              <div className="text-[11px] text-muted-foreground">{role}</div>
            </div>
            <button onClick={doLogout} className="rounded-lg p-1.5 text-muted-foreground transition hover:bg-destructive/10 hover:text-destructive" aria-label={t('nav.logout')}>
              <LogOut size={16} />
            </button>
          </div>
        </div>
      </aside>

      {/* Mobile header */}
      <div className="md:hidden">
        <header className="glass sticky top-0 z-30 flex items-center justify-between border-b px-4 py-3">
          <div className="flex items-center gap-2">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-gradient-to-br from-primary-600 to-emerald-600 text-white">
              <Store size={16} />
            </div>
            <div className="font-bold text-primary-700 dark:text-primary-300">{t('app.name')}</div>
          </div>
          <div className="flex items-center gap-1">
            <button onClick={() => setDark(!dark)} className="rounded-lg p-2 text-muted-foreground" aria-label="Toggle dark mode">
              {dark ? <Sun size={20} /> : <Moon size={20} />}
            </button>
            <button onClick={cycleLang} className="rounded-lg p-2 text-muted-foreground" aria-label="Change language">
              <Languages size={20} />
            </button>
            <button onClick={() => setMenuOpen(!menuOpen)} aria-label="Menu" className="rounded-lg p-2 text-muted-foreground">
              {menuOpen ? <X size={22} /> : <Menu size={22} />}
            </button>
          </div>
        </header>
        {menuOpen && (
          <div className="fixed inset-0 z-40 bg-black/40 backdrop-blur-sm" onClick={() => setMenuOpen(false)}>
            <div className="glass absolute right-0 top-0 h-full w-72 space-y-1 overflow-y-auto border-l p-4" onClick={(e) => e.stopPropagation()}>
              <div className="mb-3 flex items-center gap-2">
                <div className="flex h-9 w-9 items-center justify-center rounded-full bg-gradient-to-br from-primary-500 to-emerald-500 text-xs font-bold text-white">
                  {(fullName || 'U').split(' ').map((w) => w[0]).slice(0, 2).join('')}
                </div>
                <div>
                  <div className="text-sm font-semibold">{fullName}</div>
                  <div className="text-[11px] text-muted-foreground">{role}</div>
                </div>
              </div>
              <nav className="space-y-1">
                {navItems.map((item) => (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    end={item.to === '/'}
                    onClick={() => setMenuOpen(false)}
                    className={({ isActive }) =>
                      `flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium ${
                        isActive ? 'bg-primary-500/12 text-primary-700 dark:text-primary-300' : 'text-muted-foreground'
                      }`
                    }
                  >
                    <item.icon size={18} /> {t(`nav.${item.key}`)}
                  </NavLink>
                ))}
                {role === 'ADMIN' && (
                  <NavLink to="/admin" onClick={() => setMenuOpen(false)} className="flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium text-amber-600">
                    <Shield size={18} /> {t('nav.admin')}
                  </NavLink>
                )}
                <button onClick={doLogout} className="flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-sm text-destructive">
                  <LogOut size={18} /> {t('nav.logout')}
                </button>
              </nav>
            </div>
          </div>
        )}
      </div>

      {/* Content */}
      <main className="flex-1 min-w-0 px-4 py-5 md:px-8 md:py-7">
        <Outlet />
      </main>

      {/* Mobile bottom nav */}
      <nav className="glass md:hidden fixed bottom-0 inset-x-0 z-30 flex justify-around border-t py-2">
        {mobileItems.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.to === '/'}
            className={({ isActive }) =>
              `flex flex-col items-center gap-0.5 rounded-lg px-2 py-1 text-[10px] transition-colors ${
                isActive ? 'text-primary-600 dark:text-primary-300 font-semibold' : 'text-muted-foreground'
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
