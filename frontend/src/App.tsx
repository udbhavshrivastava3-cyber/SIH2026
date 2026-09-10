import { Suspense, lazy } from 'react'
import { Navigate, Route, Routes, useLocation } from 'react-router-dom'
import { useAuth } from './context/AuthContext'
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
const Schemes = lazy(() => import('./pages/Schemes'))
const Risks = lazy(() => import('./pages/Risks'))
const ActionPlan = lazy(() => import('./pages/ActionPlan'))
const Advisor = lazy(() => import('./pages/Advisor'))
const Reports = lazy(() => import('./pages/Reports'))
const Profile = lazy(() => import('./pages/Profile'))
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
          <Route index element={<Dashboard />} />
          <Route path="onboarding" element={<Onboarding />} />
          <Route path="business" element={<Onboarding />} />
          <Route path="financials" element={<Financials />} />
          <Route path="market" element={<Market />} />
          <Route path="schemes" element={<Schemes />} />
          <Route path="risks" element={<Risks />} />
          <Route path="action-plan" element={<ActionPlan />} />
          <Route path="advisor" element={<Advisor />} />
          <Route path="reports" element={<Reports />} />
          <Route path="profile" element={<Profile />} />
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
