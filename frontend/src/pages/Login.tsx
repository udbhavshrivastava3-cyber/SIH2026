import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import {
  TrendingUp, Award, MessageCircle, Sparkles, Languages,
} from 'lucide-react'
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
  const [showForgot, setShowForgot] = useState(false)
  const [forgotSent, setForgotSent] = useState(false)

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

  // Password reset activates once an email backend is configured (see env docs).
  const submitForgot = (e: React.FormEvent) => {
    e.preventDefault()
    setForgotSent(true)
  }

  const fillDemo = () => {
    setEmail('demo@gum.in')
    setPassword('Demo@1234')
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
            {t('auth.login_title')}
          </h2>
          <div className="space-y-3">
            {features.map((f) => (
              <div key={f.key} className="flex items-center gap-3 rounded-xl bg-white/10 px-4 py-3 backdrop-blur">
                <f.icon size={18} className="shrink-0 text-saffron-400" />
                <span className="text-sm font-medium text-white/90">{t(f.key)}</span>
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
        <div className="w-full max-w-md">
          <div className="mb-6 text-center lg:hidden">
            <div className="text-3xl font-extrabold text-primary-700 dark:text-primary-300">{t('app.name')}</div>
            <div className="text-sm text-muted-foreground">{t('app.tagline')}</div>
          </div>

          <div className="card p-6 sm:p-8">
            {showForgot ? (
              <>
                <h1 className="text-2xl font-bold tracking-tight">{t('auth.forgot_title')}</h1>
                <p className="mt-1 text-sm text-muted-foreground">{t('auth.forgot_body')}</p>
                {forgotSent ? (
                  <div className="mt-4 rounded-lg border border-primary/30 bg-primary/5 px-3 py-2.5 text-sm font-medium text-primary">
                    {t('auth.reset_sent')}
                  </div>
                ) : (
                  <form onSubmit={submitForgot} className="mt-5 space-y-4">
                    <div>
                      <label className="label">{t('auth.email')}</label>
                      <input className="input" type="email" required value={email}
                             onChange={(e) => setEmail(e.target.value)} autoComplete="email" />
                    </div>
                    <button className="btn-primary w-full">{t('auth.send_reset')}</button>
                  </form>
                )}
                <button className="mt-4 w-full text-center text-sm font-semibold text-primary hover:underline"
                        onClick={() => { setShowForgot(false); setForgotSent(false) }}>
                  {t('auth.back_to_login')}
                </button>
              </>
            ) : (
              <>
                <h1 className="text-2xl font-bold tracking-tight">{t('auth.login_title')}</h1>
                <p className="mt-1 text-sm text-muted-foreground">{t('auth.welcome_back_sub')}</p>

                {error && (
                  <div className="mt-4 rounded-lg border border-destructive/25 bg-destructive/10 px-3 py-2.5 text-sm font-medium text-destructive">
                    {error}
                  </div>
                )}

                <form onSubmit={submit} className="mt-6 space-y-4">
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
                  <button type="button" className="w-full text-center text-sm font-medium text-muted-foreground hover:text-primary"
                          onClick={() => setShowForgot(true)}>
                    {t('auth.forgot_password')}
                  </button>
                </form>
              </>
            )}

            <div className="mt-5 text-sm text-center text-muted-foreground">
              {t('auth.no_account')}{' '}
              <Link to="/signup" className="font-semibold text-primary-600 hover:underline dark:text-primary-300">{t('auth.signup')}</Link>
            </div>
          </div>

          <button onClick={fillDemo}
                  className="mt-4 w-full rounded-xl border border-dashed border-primary-300 bg-primary-500/5 px-4 py-3 text-sm font-medium text-primary-700 transition hover:bg-primary-500/10 dark:border-primary-300/40 dark:text-primary-300">
            {t('auth.demo_hint')}
          </button>
        </div>
      </div>
    </div>
  )
}
