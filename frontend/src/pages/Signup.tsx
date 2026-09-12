import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import {
  TrendingUp, Award, MessageCircle, Sparkles, Languages,
} from 'lucide-react'
import { api, friendlyError } from '../api/client'
import { useAuth } from '../context/AuthContext'
import { setLanguage, getLanguage, Lang } from '../i18n'

export default function Signup() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const { login } = useAuth()
  const [form, setForm] = useState({ full_name: '', email: '', password: '', phone: '' })
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const [lang, setLangState] = useState<Lang>(getLanguage())

  const cycleLang = () => {
    const order: Lang[] = ['en', 'hi', 'hinglish']
    const next = order[(order.indexOf(lang) + 1) % order.length]
    setLangState(next)
    setLanguage(next)
  }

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

  const features = [
    { icon: TrendingUp, key: 'dashboard.financial_snapshot' },
    { icon: Award, key: 'schemes.title' },
    { icon: MessageCircle, key: 'advisor.title' },
  ]

  return (
    <div className="flex min-h-screen">
      {/* Brand panel */}
      <div className="relative hidden w-[46%] flex-col justify-between overflow-hidden bg-gradient-to-br from-primary-700 via-emerald-700 to-teal-800 p-10 text-white lg:flex">
        <div className="pointer-events-none absolute -right-24 -top-24 h-96 w-96 rounded-full bg-white/10 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-32 -left-16 h-80 w-80 rounded-full bg-saffron-400/20 blur-3xl" />
        <div className="relative">
          <div className="flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-white/15 backdrop-blur">
              <Sparkles size={22} />
            </div>
            <div>
              <div className="text-xl font-extrabold tracking-tight">{t('app.name')}</div>
              <div className="text-sm text-white/70">{t('app.tagline')}</div>
            </div>
          </div>
        </div>
        <div className="relative space-y-6">
          <h2 className="max-w-md text-3xl font-bold leading-snug">
            {t('auth.signup_title')}
          </h2>
          <div className="space-y-3">
            {features.map((f) => (
              <div key={f.key} className="flex items-center rounded-xl bg-white/10 px-4 py-3 backdrop-blur">
                <f.icon size={18} className="shrink-0 text-saffron-400" />
                <span className="ml-3 text-sm font-medium text-white/90">{t(f.key)}</span>
              </div>
            ))}
          </div>
        </div>
        <div className="relative text-xs text-white/60">
          {t('app.name')} · {t('app.tagline')}
        </div>
      </div>

      {/* Form panel */}
      <div className="relative flex flex-1 items-center justify-center p-4">
        <button
          onClick={cycleLang}
          className="absolute right-4 top-4 inline-flex items-center gap-1.5 rounded-full border bg-card px-3 py-1.5 text-xs font-semibold text-muted-foreground transition hover:text-foreground"
        >
          <Languages size={14} />
          {lang === 'en' ? 'EN' : lang === 'hi' ? 'हिं' : 'Hinglish'}
        </button>

        <div className="w-full max-w-md">
          <div className="mb-6 text-center lg:hidden">
            <div className="text-3xl font-extrabold text-primary-700 dark:text-primary-300">{t('app.name')}</div>
          </div>

          <div className="card card-hover p-6 sm:p-8">
            <h1 className="text-2xl font-bold tracking-tight">{t('auth.signup_title')}</h1>
            <p className="mt-1 text-sm text-muted-foreground">{t('app.tagline')}</p>

            {error && (
              <div className="mt-4 rounded-xl border border-destructive/20 bg-destructive/10 px-3 py-2.5 text-sm font-medium text-destructive">
                {error}
              </div>
            )}

            <form onSubmit={submit} className="mt-6 space-y-4">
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

            <div className="mt-5 text-sm text-center text-muted-foreground">
              {t('auth.have_account')}{' '}
              <Link to="/login" className="font-semibold text-primary-600 hover:underline dark:text-primary-300">{t('auth.login')}</Link>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
