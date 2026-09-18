import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { AlertTriangle, CheckCircle2, FileDown, FileText, ListChecks } from 'lucide-react'
import { api } from '../api/client'
import { ErrorState } from '../components/ErrorState'
import { useBusiness } from '../context/BusinessContext'

type ReportKind = 'business-plan' | 'risk' | 'action-plan'

export default function Reports() {
  const { t } = useTranslation()
  const { bizId } = useBusiness()
  const [loading, setLoading] = useState<ReportKind | null>(null)
  const [error, setError] = useState('')

  const { data: latest } = useQuery({
    queryKey: ['financials-latest', bizId],
    queryFn: async () => (await api.get(`/business/${bizId}/financials/latest`)).data,
    enabled: bizId > 0,
  })

  const hasFinancials = !!latest?.projection

  const generate = async (kind: ReportKind) => {
    if (bizId === 0) return
    setLoading(kind)
    setError('')
    try {
      const response = await api.post(`/business/${bizId}/reports/${kind}`, {}, {
        responseType: 'blob',
      })
      const url = window.URL.createObjectURL(new Blob([response.data], { type: 'application/pdf' }))
      const a = document.createElement('a')
      a.href = url
      a.download = `${kind.replace('-', '_')}.pdf`
      document.body.appendChild(a)
      a.click()
      document.body.removeChild(a)
      window.URL.revokeObjectURL(url)
    } catch (err) {
      const anyErr = err as { response?: { data?: Blob } }
      let msg = 'Could not generate the report. Please try again.'
      if (anyErr.response?.data instanceof Blob) {
        try {
          const text = await anyErr.response.data.text()
          const parsed = JSON.parse(text)
          if (parsed.detail) msg = parsed.detail
        } catch { /* keep default msg */ }
      }
      setError(msg)
    } finally {
      setLoading(null)
    }
  }

  if (bizId === 0) return <ErrorState message={t('dashboard.no_business')} />

  const cards: { kind: ReportKind; icon: typeof FileText; tileCls: string; titleKey: string; descKey: string; needsFinancials?: boolean }[] = [
    {
      kind: 'business-plan', icon: FileText, tileCls: 'bg-primary/10 text-primary',
      titleKey: 'reports.biz_title', descKey: 'reports.biz_desc', needsFinancials: true,
    },
    {
      kind: 'risk', icon: AlertTriangle, tileCls: 'bg-saffron-500/10 text-saffron-600 dark:text-saffron-400',
      titleKey: 'reports.risk_title', descKey: 'reports.risk_desc',
    },
    {
      kind: 'action-plan', icon: ListChecks, tileCls: 'bg-success/10 text-success',
      titleKey: 'reports.action_title', descKey: 'reports.action_desc',
    },
  ]

  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <h1>{t('reports.title')}</h1>
      <p className="text-base text-muted-foreground">{t('reports.subtitle')}</p>

      {!hasFinancials && (
        <div className="rounded-lg border border-saffron-500/30 bg-saffron-500/10 px-3 py-2 text-sm text-saffron-700 dark:text-saffron-400">
          {t('reports.need_financials')}
        </div>
      )}
      {error && <div className="rounded-lg bg-destructive/10 px-3 py-2 text-sm text-destructive">{error}</div>}

      <div className="grid gap-4 md:grid-cols-3">
        {cards.map(({ kind, icon: Icon, tileCls, titleKey, descKey, needsFinancials }) => {
          const disabled = loading !== null || (needsFinancials && !hasFinancials)
          return (
            <div key={kind} className="card flex flex-col">
              <div className={`icon-tile h-12 w-12 ${tileCls}`}>
                <Icon size={24} />
              </div>
              <h2 className="mt-3 text-base font-semibold">{t(titleKey)}</h2>
              <p className="mt-1.5 flex-1 text-sm text-muted-foreground">{t(descKey)}</p>
              <ul className="mt-2 space-y-1 text-xs text-muted-foreground">
                {(kind === 'business-plan'
                  ? ['reports.incl_summary', 'reports.incl_financials', 'reports.incl_materials', 'reports.incl_location', 'reports.incl_schemes']
                  : kind === 'risk'
                    ? ['reports.risk_incl_1', 'reports.risk_incl_2', 'reports.risk_incl_3']
                    : ['reports.action_incl_1', 'reports.action_incl_2', 'reports.action_incl_3']
                ).map((k) => (
                  <li key={k} className="flex items-center gap-1.5">
                    <CheckCircle2 size={12} className="shrink-0 text-success" /> {t(k)}
                  </li>
                ))}
              </ul>
              <button className="btn-primary mt-4 w-full" disabled={disabled} onClick={() => generate(kind)}>
                <FileDown size={16} />
                {loading === kind ? t('reports.generating') : t('reports.generate_btn')}
              </button>
            </div>
          )
        })}
      </div>

      <div className="card bg-muted/50 text-sm text-muted-foreground">{t('reports.integrity_note')}</div>
    </div>
  )
}
