import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { CheckCircle2, FileDown, FileText } from 'lucide-react'
import { api } from '../api/client'
import { ErrorState } from '../components/ErrorState'
import { useBusiness } from '../context/BusinessContext'

export default function Reports() {
  const { t } = useTranslation()
  const { bizId } = useBusiness()
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const { data: latest } = useQuery({
    queryKey: ['financials-latest', bizId],
    queryFn: async () => (await api.get(`/business/${bizId}/financials/latest`)).data,
    enabled: bizId > 0,
  })

  const hasFinancials = !!latest?.projection

  const generate = async () => {
    if (bizId === 0) return
    setLoading(true)
    setError('')
    try {
      const response = await api.post(`/business/${bizId}/reports/business-plan`, {}, {
        responseType: 'blob',
      })
      const url = window.URL.createObjectURL(new Blob([response.data], { type: 'application/pdf' }))
      const a = document.createElement('a')
      a.href = url
      a.download = 'business_plan.pdf'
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
      setLoading(false)
    }
  }

  if (bizId === 0) return <ErrorState message={t('dashboard.no_business')} />

  return (
    <div className="mx-auto max-w-2xl space-y-4">
      <h1>{t('reports.title')}</h1>

      <div className="card">
        <div className="flex items-start gap-4">
          <div className="icon-tile h-12 w-12 bg-primary/10 text-primary">
            <FileText size={24} />
          </div>
          <div className="flex-1">
            <h2 className="text-base font-semibold">{t('reports.business_plan')}</h2>
            <p className="mt-2 text-sm font-medium text-muted-foreground">{t('reports.includes')}:</p>
            <ul className="mt-1.5 grid gap-1 text-sm sm:grid-cols-2">
              {[
                'reports.incl_summary',
                'reports.incl_financials',
                'reports.incl_market',
                'reports.incl_risks',
                'reports.incl_schemes',
                'reports.incl_plan',
              ].map((k) => (
                <li key={k} className="flex items-center gap-1.5">
                  <CheckCircle2 size={14} className="shrink-0 text-success" />
                  {t(k)}
                </li>
              ))}
            </ul>
          </div>
        </div>

        {!hasFinancials && (
          <div className="mt-3 rounded-lg border border-saffron-500/30 bg-saffron-500/10 px-3 py-2 text-sm text-saffron-700 dark:text-saffron-400">
            {t('reports.need_financials')}
          </div>
        )}
        {error && <div className="mt-3 rounded-lg bg-destructive/10 px-3 py-2 text-sm text-destructive">{error}</div>}
        <button className="btn-primary mt-4" onClick={generate} disabled={loading || !hasFinancials}>
          <FileDown size={16} />
          {loading ? t('reports.generating') : t('reports.generate')}
        </button>
      </div>

      <div className="card bg-muted/50 text-sm text-muted-foreground">
        {t('reports.integrity_note')}
      </div>
    </div>
  )
}
