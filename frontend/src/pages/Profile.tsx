import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useAuth } from '../context/AuthContext'
import { setLanguage, getLanguage, Lang } from '../i18n'
import { api } from '../api/client'
import { useQuery } from '@tanstack/react-query'

const LANGS: { code: Lang; label: string }[] = [
  { code: 'en', label: 'English' },
  { code: 'hi', label: 'हिन्दी (Hindi)' },
  { code: 'hinglish', label: 'Hinglish' },
]

export default function Profile() {
  const { t } = useTranslation()
  const { fullName, email } = useAuth()
  const [lang, setLang] = useState<Lang>(getLanguage())
  const [saved, setSaved] = useState(false)

  const { data: business } = useQuery({
    queryKey: ['my-business'],
    queryFn: async () => (await api.get('/business/me')).data,
  })

  const changeLang = (l: Lang) => {
    setLang(l)
    setLanguage(l)
    setSaved(true)
    setTimeout(() => setSaved(false), 1500)
  }

  return (
    <div className="max-w-lg mx-auto space-y-4">
      <h1 className="text-xl font-bold">{t('profile.title')}</h1>

      <div className="card">
        <div className="text-sm text-muted-foreground">{t('auth.full_name')}</div>
        <div className="font-semibold">{fullName || '—'}</div>
        <div className="mt-2 text-sm text-muted-foreground">{t('auth.email')}</div>
        <div className="font-semibold">{email || '—'}</div>
      </div>

      <div className="card">
        <h2 className="font-semibold mb-2">{t('profile.language')}</h2>
        <div className="grid gap-2">
          {LANGS.map((l) => (
            <button key={l.code} onClick={() => changeLang(l.code)}
                    className={`rounded-xl border px-4 py-3 text-left text-sm font-medium transition ${
                      lang === l.code ? 'border-primary-500 bg-primary-50 text-primary-700' : 'border-border'
                    }`}>
              {l.label}
            </button>
          ))}
        </div>
        {saved && <div className="mt-2 text-sm text-primary-600">{t('profile.saved')} ✓</div>}
      </div>

      {business?.id > 0 && (
        <div className="card">
          <h2 className="font-semibold mb-2">{t('nav.business')}</h2>
          <div className="text-sm space-y-1">
            <div><b>{business.name}</b> {business.is_demo && <span className="chip bg-amber-100 text-amber-700">{t('common.demo_badge')}</span>}</div>
            <div className="text-muted-foreground">
              {[business.village, business.block, business.district, business.state].filter(Boolean).join(', ') || t('common.not_set')}
            </div>
            <div className="text-muted-foreground">{business.stage}</div>
          </div>
        </div>
      )}
    </div>
  )
}
