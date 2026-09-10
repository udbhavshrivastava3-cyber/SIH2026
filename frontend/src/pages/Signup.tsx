import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { api, friendlyError } from '../api/client'
import { useAuth } from '../context/AuthContext'

export default function Signup() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const { login } = useAuth()
  const [form, setForm] = useState({ full_name: '', email: '', password: '', phone: '' })
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    if (form.password.length < 8) {
      setError('Password must be at least 8 characters.')
      return
    }
    setLoading(true)
    try {
      const { data } = await api.post('/auth/signup', { ...form, phone: form.phone || null })
      login(data.access_token, data.role, data.full_name, data.email)
      navigate('/onboarding')
    } catch (err) {
      setError(friendlyError(err))
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center p-4 bg-gradient-to-b from-primary-50 to-stone-50">
      <div className="w-full max-w-sm">
        <div className="text-center mb-6">
          <div className="text-3xl font-extrabold text-primary-700">{t('app.name')}</div>
        </div>
        <div className="card">
          <h1 className="text-xl font-bold mb-4">{t('auth.signup_title')}</h1>
          {error && <div className="mb-3 rounded-xl bg-red-50 px-3 py-2 text-sm text-red-700">{error}</div>}
          <form onSubmit={submit} className="space-y-3">
            <div>
              <label className="label">{t('auth.full_name')}</label>
              <input className="input" required value={form.full_name}
                     onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
            </div>
            <div>
              <label className="label">{t('auth.email')}</label>
              <input className="input" type="email" required value={form.email}
                     onChange={(e) => setForm({ ...form, email: e.target.value })} />
            </div>
            <div>
              <label className="label">{t('auth.phone')}</label>
              <input className="input" type="tel" value={form.phone}
                     onChange={(e) => setForm({ ...form, phone: e.target.value })} />
            </div>
            <div>
              <label className="label">{t('auth.password')}</label>
              <input className="input" type="password" required minLength={8} value={form.password}
                     onChange={(e) => setForm({ ...form, password: e.target.value })} />
            </div>
            <button className="btn-primary w-full" disabled={loading}>
              {loading ? '...' : t('auth.signup')}
            </button>
          </form>
          <div className="mt-4 text-sm text-center text-stone-600">
            {t('auth.have_account')}{' '}
            <Link to="/login" className="font-semibold text-primary-600">{t('auth.login')}</Link>
          </div>
        </div>
      </div>
    </div>
  )
}
