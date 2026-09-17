import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useAuth } from '../context/AuthContext'
import { setLanguage, LANGUAGES, type Lang, getLanguage } from '../i18n'
import { useQuery } from '@tanstack/react-query'
import { api } from '../api/client'
import { useBusiness } from '../context/BusinessContext'
import { Check } from 'lucide-react'

export default function Profile() {
  const { t } = useTranslation()
  const { fullName, email, role } = useAuth()
  const { businesses } = useBusiness()
  const [lang, setLang] = useState<Lang>(getLanguage())
  const [saved, setSaved] = useState(false)

  const changeLang = (l: Lang) => {
    setLang(l)
    setLanguage(l)
    setSaved(true)
    setTimeout(() => setSaved(false), 1500)
  }

  return (
    <div className="mx-auto max-w-2xl space-y-4">
      <h1>{t('profile.title')}</h1>

      <div className="card">
        <div className="flex items-center gap-4">
          <div className="flex h-14 w-14 items-center justify-center rounded-full bg-primary text-lg font-bold text-primary-foreground">
            {(fullName || 'U').split(' ').map((w) => w[0]).slice(0, 2).join('').toUpperCase()}
          </div>
          <div>
            <div className="font-semibold">{fullName || '—'}</div>
            <div className="text-sm text-muted-foreground">{email || '—'}</div>
            <div className="mt-1 chip bg-accent text-accent-foreground">
              {role === 'ADMIN' ? t('profile_menu.role_admin') : t('profile_menu.role_user')}
            </div>
          </div>
        </div>
      </div>

      <div className="card">
        <h2 className="text-base font-semibold">{t('profile.language')}</h2>
        <p className="mt-0.5 text-sm text-muted-foreground">{t('profile.language_note')}</p>
        <div className="mt-3 grid gap-2 sm:grid-cols-2">
          {LANGUAGES.map((l) => (
            <button key={l.code} onClick={() => changeLang(l.code)}
                    className={`flex items-center justify-between rounded-lg border px-4 py-2.5 text-left text-sm font-medium transition ${
                      lang === l.code ? 'border-primary bg-primary/5 text-primary' : 'border-border bg-card hover:border-primary/40'
                    }`}>
              <span>{l.native}</span>
              <span className="text-xs text-muted-foreground">{l.label}</span>
              {lang === l.code && <Check size={15} />}
            </button>
          ))}
        </div>
        {saved && <div className="mt-2 text-sm font-medium text-primary">{t('profile.saved')} ✓</div>}
      </div>

      {/* All my businesses */}
      {businesses.length > 0 && (
        <div className="card">
          <h2 className="text-base font-semibold">{t('header.business_switcher')}</h2>
          <div className="mt-3 space-y-2">
            {businesses.map((b) => (
              <div key={b.id} className="rounded-lg border px-3.5 py-2.5">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-medium">{b.name}</span>
                  {b.is_demo && <span className="chip bg-saffron-500/15 text-saffron-600 dark:text-saffron-400">{t('common.demo_badge')}</span>}
                </div>
                <div className="text-xs text-muted-foreground">
                  {[b.village, b.district, b.state].filter(Boolean).join(', ') || t('common.not_set')}
                  {b.category_name ? ` • ${b.category_name}` : ''}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
