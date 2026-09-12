import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { FileDown } from 'lucide-react'
import { api } from '../api/client'
import { ErrorState } from '../components/ErrorState'

export default function Reports() {
  const { t } = useTranslation()
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const { data: business } = useQuery({
    queryKey: ['my-business'],
    queryFn: async () => (await api.get('/business/me')).data,
  })
  const { data: latest } = useQuery({
    queryKey: ['financials-latest', business?.id > 0 ? business.id : null],
    queryFn: async () => (await api.get(`/business/${business.id}/financials/latest`)).data,
    enabled: !!business && business.id > 0,
  })

  const bizId = business?.exists && business.id > 0 ? business.id : null
  const hasFinancials = !!latest?.projection

  const generate = async () => {
    if (!bizId) return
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

  if (!bizId) return <ErrorState message={t('dashboard.no_business')} />

  return (
    <div className="max-w-lg mx-auto space-y-4">
      <h1 className="text-xl font-bold">{t('reports.title')}</h1>

      <div className="card">
        <div className="flex items-center gap-3">
          <div className="rounded-xl bg-primary-50 p-3">
            <FileDown className="text-primary-600" size={28} />
          </div>
          <div className="flex-1">
            <h2 className="font-semibold">{t('reports.business_plan')}</h2>
            <p className="text-xs text-muted-foreground">
              Executive summary, financials, cash flow, risks, schemes, action plan.
            </p>
          </div>
        </div>
        {!hasFinancials && (
          <div className="mt-3 rounded-xl bg-amber-50 px-3 py-2 text-sm text-amber-800">
            {t('reports.need_financials')}
          </div>
        )}
        {error && <div className="mt-3 rounded-xl bg-red-50 px-3 py-2 text-sm text-red-700">{error}</div>}
        <button className="btn-primary mt-4" onClick={generate} disabled={loading || !hasFinancials}>
          {loading ? t('reports.generating') : t('reports.generate')}
        </button>
      </div>

      <div className="card bg-muted/60 text-xs text-muted-foreground">
        Financial numbers in the PDF come directly from the deterministic financial engine —
        never from the AI. The AI only writes explanations.
      </div>
    </div>
  )
}
