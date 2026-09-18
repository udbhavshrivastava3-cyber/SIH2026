import { useState } from 'react'
import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import {
  LayoutDashboard, Store, MessageCircle, Calculator, Store as MarketIcon,
  Award, AlertTriangle, ListChecks, FileText, IndianRupee, Menu, X, Search,
  LifeBuoy, User, Boxes, MapPinned,
} from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import BusinessSwitcher from '../components/BusinessSwitcher'
import ProfileMenu from '../components/ProfileMenu'
import LanguageSwitcher from '../components/LanguageSwitcher'
import ThemeToggle from '../components/ThemeToggle'
import NotificationMenu from '../components/NotificationMenu'
import AdvisorDrawer from '../components/AdvisorDrawer'

const navItems = [
  { to: '/', key: 'dashboard', icon: LayoutDashboard },
  { to: '/business', key: 'business', icon: Store },
  { to: '/financials', key: 'financials', icon: Calculator },
  { to: '/materials', key: 'materials', icon: Boxes },
  { to: '/market', key: 'market', icon: MarketIcon },
  { to: '/locations', key: 'locations', icon: MapPinned },
  { to: '/prices', key: 'prices', icon: IndianRupee },
  { to: '/schemes', key: 'schemes', icon: Award },
  { to: '/risks', key: 'risks', icon: AlertTriangle },
  { to: '/action-plan', key: 'action_plan', icon: ListChecks },
  { to: '/advisor', key: 'advisor', icon: MessageCircle },
  { to: '/reports', key: 'reports', icon: FileText },
]

const mobileItems = [
  { to: '/', key: 'dashboard', icon: LayoutDashboard },
  { to: '/financials', key: 'financials', icon: Calculator },
  { to: '/advisor', key: 'advisor', icon: MessageCircle },
  { to: '/market', key: 'market', icon: MarketIcon },
  { to: '/business', key: 'business', icon: Store },
]

export default function Layout() {
  const { t } = useTranslation()
  const { fullName, role } = useAuth()
  const navigate = useNavigate()
  const [menuOpen, setMenuOpen] = useState(false)
  const [search, setSearch] = useState('')

  const sections = [
    { to: '/', keys: ['dashboard', 'health', 'score'] },
    { to: '/business', keys: ['business', 'onboarding'] },
    { to: '/financials', keys: ['financials', 'cash', 'profit', 'revenue', 'loan'] },
    { to: '/materials', keys: ['material', 'raw', 'supplier'] },
    { to: '/market', keys: ['market', 'competitor', 'swot'] },
    { to: '/locations', keys: ['location', 'map', 'opportunity'] },
    { to: '/prices', keys: ['price', 'product', 'margin'] },
    { to: '/schemes', keys: ['scheme', 'government', 'subsidy', 'loan'] },
    { to: '/risks', keys: ['risk', 'threat'] },
    { to: '/action-plan', keys: ['action', 'plan', 'todo'] },
    { to: '/advisor', keys: ['advisor', 'ai', 'chat'] },
    { to: '/reports', keys: ['report', 'pdf'] },
    { to: '/profile', keys: ['profile', 'settings', 'language'] },
    { to: '/help', keys: ['help', 'support', 'faq'] },
  ]
  const searchResults = search.trim()
    ? sections.filter((s) => s.keys.some((k) => k.includes(search.trim().toLowerCase()))).slice(0, 6)
    : []

  const doLogout = () => {
    navigate('/login')
  }

  return (
    <div className="min-h-screen">
      {/* ---------- Top header ---------- */}
      <header className="glass sticky top-0 z-40 border-b">
        <div className="flex items-center gap-3 px-4 py-2.5 md:px-6">
          {/* Brand */}
          <button
            className="flex shrink-0 items-center gap-2"
            onClick={() => navigate('/')}
            aria-label={t('app.name')}
          >
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-primary text-primary-foreground">
              <Store size={18} />
            </div>
            <div className="hidden text-left sm:block">
              <div className="text-sm font-bold leading-tight text-primary">{t('app.name')}</div>
              <div className="text-[11px] leading-tight text-muted-foreground">{t('app.tagline')}</div>
            </div>
          </button>

          {/* Business switcher */}
          <div className="ml-1 min-w-0 flex-1 md:ml-4 md:flex-none">
            <BusinessSwitcher />
          </div>

          {/* Search (desktop) */}
          <div className="relative ml-auto hidden w-64 lg:block">
            <Search size={15} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground" />
            <input
              className="input !py-2 !pl-9 text-sm"
              placeholder={t('header.search_placeholder')}
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
            {searchResults.length > 0 && (
              <div className="pop-panel page-in absolute right-0 top-[calc(100%+6px)] z-50 w-full py-1.5">
                {searchResults.map((r) => (
                  <button
                    key={r.to}
                    className="flex w-full items-center px-3.5 py-2 text-left text-sm font-medium hover:bg-muted"
                    onClick={() => { setSearch(''); navigate(r.to) }}
                  >
                    {t(`nav.${r.keys[0]}`)}
                  </button>
                ))}
              </div>
            )}
          </div>

          {/* Right controls */}
          <div className="ml-auto flex items-center gap-1.5 md:ml-3">
            <div className="hidden md:block"><LanguageSwitcher /></div>
            <ThemeToggle />
            <div className="hidden sm:block"><NotificationMenu /></div>
            <ProfileMenu />
            {/* Mobile hamburger */}
            <button
              className="flex h-9 w-9 items-center justify-center rounded-lg border bg-card text-muted-foreground md:hidden"
              onClick={() => setMenuOpen(!menuOpen)}
              aria-label={t('nav.menu')}
            >
              {menuOpen ? <X size={18} /> : <Menu size={18} />}
            </button>
          </div>
        </div>

        {/* Horizontal nav (desktop) */}
        <nav className="hidden items-center gap-0.5 overflow-x-auto border-t px-4 py-1.5 md:flex md:px-6">
          {navItems.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === '/'}
              className={({ isActive }) =>
                `flex shrink-0 items-center gap-1.5 rounded-md px-3 py-1.5 text-sm font-medium transition-colors ${
                  isActive
                    ? 'bg-primary text-primary-foreground'
                    : 'text-muted-foreground hover:bg-muted hover:text-foreground'
                }`
              }
            >
              <item.icon size={15} />
              {t(`nav.${item.key}`)}
            </NavLink>
          ))}
          {role === 'ADMIN' && (
            <NavLink
              to="/admin"
              className={({ isActive }) =>
                `ml-auto flex shrink-0 items-center gap-1.5 rounded-md px-3 py-1.5 text-sm font-semibold transition-colors ${
                  isActive ? 'bg-saffron-500 text-white' : 'text-saffron-600 hover:bg-saffron-500/10 dark:text-saffron-400'
                }`
              }
            >
              {t('nav.admin')}
            </NavLink>
          )}
        </nav>
      </header>

      {/* Mobile drawer */}
      {menuOpen && (
        <div className="fixed inset-0 z-50 bg-black/40" onClick={() => setMenuOpen(false)}>
          <div
            className="pop-panel absolute right-0 top-0 h-full w-72 overflow-y-auto rounded-none p-3"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="mb-3 flex items-center justify-between">
              <div className="text-sm font-bold text-primary">{t('app.name')}</div>
              <button onClick={() => setMenuOpen(false)} className="rounded-lg p-2 text-muted-foreground" aria-label={t('common.close')}>
                <X size={18} />
              </button>
            </div>
            <div className="mb-3"><BusinessSwitcher compact /></div>
            <nav className="space-y-0.5">
              {[...navItems, { to: '/help', key: 'help', icon: LifeBuoy }, { to: '/profile', key: 'profile', icon: User }].map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.to === '/'}
                  onClick={() => setMenuOpen(false)}
                  className={({ isActive }) =>
                    `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium ${
                      isActive ? 'bg-primary text-primary-foreground' : 'text-foreground hover:bg-muted'
                    }`
                  }
                >
                  <item.icon size={17} /> {t(`nav.${item.key}`)}
                </NavLink>
              ))}
              {role === 'ADMIN' && (
                <NavLink to="/admin" onClick={() => setMenuOpen(false)}
                         className="flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-semibold text-saffron-600">
                  {t('nav.admin')}
                </NavLink>
              )}
            </nav>
          </div>
        </div>
      )}

      {/* Content */}
      <main className="page-in mx-auto min-h-[calc(100vh-7.5rem)] w-full max-w-7xl px-4 py-6 md:px-6">
        <Outlet />
      </main>

      {/* Mobile bottom nav */}
      <nav className="glass fixed bottom-0 z-40 flex w-full justify-around border-t py-1.5 md:hidden">
        {mobileItems.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.to === '/'}
            className={({ isActive }) =>
              `flex flex-col items-center gap-0.5 rounded-lg px-2 py-1 text-[10px] font-medium transition-colors ${
                isActive ? 'text-primary' : 'text-muted-foreground'
              }`
            }
          >
            <item.icon size={19} />
            {t(`nav.${item.key}`)}
          </NavLink>
        ))}
      </nav>

      {/* Floating AI drawer */}
      <AdvisorDrawer />
      <div className="h-14 md:hidden" />
    </div>
  )
}
