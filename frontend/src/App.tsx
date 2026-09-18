import { Suspense, lazy } from 'react'
import { Navigate, Route, Routes, useLocation } from 'react-router-dom'
import { useAuth } from './context/AuthContext'
import { useBusiness } from './context/BusinessContext'
import Layout from './layouts/Layout'
import Login from './pages/Login'
import Signup from './pages/Signup'
import { Spinner } from './components/Spinner'

// Code-split every authenticated page: the login screen loads fast even on
// low-bandwidth rural connections; heavy pages (charts, admin) load on demand.
const Onboarding = lazy(() => import('./pages/Onboarding'))
const Dashboard = lazy(() => import('./pages/Dashboard'))
const Financials = lazy(() => import('./pages/Financials'))
const Market = lazy(() => import('./pages/Market'))
const Prices = lazy(() => import('./pages/Prices'))
const Materials = lazy(() => import('./pages/Materials'))
const Locations = lazy(() => import('./pages/Locations'))
const Schemes = lazy(() => import('./pages/Schemes'))
const Risks = lazy(() => import('./pages/Risks'))
const ActionPlan = lazy(() => import('./pages/ActionPlan'))
const Advisor = lazy(() => import('./pages/Advisor'))
const Reports = lazy(() => import('./pages/Reports'))
const Profile = lazy(() => import('./pages/Profile'))
const Help = lazy(() => import('./pages/Help'))
const Admin = lazy(() => import('./pages/Admin'))

function FullPageSpinner() {
  return (
    <div className="flex min-h-[60vh] items-center justify-center">
      <Spinner />
    </div>
  )
}

function RequireAuth({ children }: { children: JSX.Element }) {
  const { token } = useAuth()
  const location = useLocation()
  if (!token) return <Navigate to="/login" state={{ from: location }} replace />
  return children
}

function RequireAdmin({ children }: { children: JSX.Element }) {
  const { token, role } = useAuth()
  if (!token) return <Navigate to="/login" replace />
  if (role !== 'ADMIN') return <Navigate to="/" replace />
  return children
}

/**
 * Auto-routing: a signed-in user with no business goes to onboarding once.
 * `once` keeps the redirect from trapping the user on the onboarding page.
 */
function RequireBusiness({ children, once = false }: { children: JSX.Element; once?: boolean }) {
  const { bizId, isLoading } = useBusiness()
  if (isLoading) return <FullPageSpinner />
  if (bizId === 0 && !once) return <Navigate to="/onboarding" replace />
  return children
}

export default function App() {
  return (
    <Suspense fallback={<FullPageSpinner />}>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/signup" element={<Signup />} />
        <Route
          path="/"
          element={
            <RequireAuth>
              <Layout />
            </RequireAuth>
          }
        >
          <Route
            index
            element={
              <RequireBusiness>
                <Dashboard />
              </RequireBusiness>
            }
          />
          <Route path="onboarding" element={<Onboarding />} />
          <Route
            path="business"
            element={
              <RequireBusiness once>
                <Onboarding />
              </RequireBusiness>
            }
          />
          {          [
            'financials',
            'market',
            'prices',
            'materials',
            'locations',
            'schemes',
            'risks',
            'action-plan',
            'advisor',
            'reports',
          ].map((p) => (
            <Route
              key={p}
              path={p}
              element={
                <RequireBusiness>
                  {lazyPages[p] as JSX.Element}
                </RequireBusiness>
              }
            />
          ))}
          <Route path="profile" element={<Profile />} />
          <Route path="help" element={<Help />} />
          <Route
            path="admin"
            element={
              <RequireAdmin>
                <Admin />
              </RequireAdmin>
            }
          />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </Suspense>
  )
}

// Map of lazily loaded pages that require a business to make sense.
const lazyPages: Record<string, JSX.Element> = {
  financials: <Financials />,
  market: <Market />,
  prices: <Prices />,
  materials: <Materials />,
  locations: <Locations />,
  schemes: <Schemes />,
  risks: <Risks />,
  'action-plan': <ActionPlan />,
  advisor: <Advisor />,
  reports: <Reports />,
}
