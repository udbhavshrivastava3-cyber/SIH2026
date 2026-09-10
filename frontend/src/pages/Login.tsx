import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { api, friendlyError } from '../api/client'
import { useAuth } from '../context/AuthContext'

export default function Login() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const { login } = useAuth()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setLoading(true)
    try {
      const { data } = await api.post('/auth/login', { email, password })
      login(data.access_token, data.role, data.full_name, data.email)
      navigate('/')
    } catch (err) {
      setError(friendlyError(err))
    } finally {
      setLoading(false)
    }
  }

  const fillDemo = () => {
    setEmail('demo@gum.in')
    setPassword('Demo@1234')
  }

  return (
    <div className="min-h-screen flex items-center justify-center p-4 bg-gradient-to-b from-primary-50 to-stone-50">
      <div className="w-full max-w-sm">
        <div className="text-center mb-6">
          <div className="text-3xl font-extrabold text-primary-700">{t('app.name')}</div>
          <div className="text-stone-500 text-sm">{t('app.tagline')}</div>
        </div>
        <div className="card">
          <h1 className="text-xl font-bold mb-4">{t('auth.login_title')}</h1>
          {error && <div className="mb-3 rounded-xl bg-red-50 px-3 py-2 text-sm text-red-700">{error}</div>}
          <form onSubmit={submit} className="space-y-3">
            <div>
              <label className="label">{t('auth.email')}</label>
              <input className="input" type="email" required value={email}
                     onChange={(e) => setEmail(e.target.value)} autoComplete="email" />
            </div>
            <div>
              <label className="label">{t('auth.password')}</label>
              <input className="input" type="password" required value={password}
                     onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" />
            </div>
            <button className="btn-primary w-full" disabled={loading}>
              {loading ? '...' : t('auth.login')}
            </button>
          </form>
          <div className="mt-4 text-sm text-center text-stone-600">
            {t('auth.no_account')}{' '}
            <Link to="/signup" className="font-semibold text-primary-600">{t('auth.signup')}</Link>
          </div>
        </div>
        <button onClick={fillDemo}
                className="mt-4 w-full rounded-xl border border-dashed border-primary-300 bg-white/70 px-4 py-3 text-sm text-primary-700">
          {t('auth.demo_hint')}
        </button>
      </div>
    </div>
  )
}
