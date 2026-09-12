import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { api, friendlyError } from '../api/client'
import { LoadingCard } from '../components/Spinner'
import { ErrorState, EmptyState } from '../components/ErrorState'

export default function Schemes() {
  const { t } = useTranslation()

  const { data: business } = useQuery({
    queryKey: ['my-business'],
    queryFn: async () => (await api.get('/business/me')).data,
  })
  const bizId = business?.exists && business.id > 0 ? business.id : null

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['schemes', bizId],
    queryFn: async () => (await api.get(`/business/${bizId}/schemes`)).data,
    enabled: !!bizId,
  })

  if (!bizId) return <ErrorState message={t('dashboard.no_business')} />
  if (isLoading) return <LoadingCard />
  if (error) return <ErrorState message={friendlyError(error)} onRetry={refetch} />

  const schemes = data?.schemes || []

  return (
    <div className="max-w-3xl mx-auto space-y-4">
      <h1 className="text-xl font-bold">{t('schemes.title')}</h1>
      <div className="card bg-amber-50 text-sm text-amber-800">{t('schemes.verify')}</div>

      {schemes.length === 0 ? (
        <EmptyState icon="📜" message={t('schemes.no_match')} />
      ) : (
        schemes.map((s: {
          id: number; name: string; authority: string; purpose: string; eligibility: string
          benefits: string; funding_type: string; required_documents: string[]
          application_process: string; official_source: string; last_verified_date: string
          needs_verification: boolean; match_score: number; match_reasons: string[]
          disclaimer: string
        }) => (
          <div key={s.id} className="card">
            <div className="flex items-start justify-between gap-2 flex-wrap">
              <div>
                <h2 className="font-bold">{s.name}</h2>
                <div className="text-xs text-muted-foreground">{s.authority}</div>
              </div>
              <div className="flex flex-col items-end gap-1">
                <span className="chip bg-primary-100 text-primary-700">
                  {t('schemes.match')} {Math.round(s.match_score)}
                </span>
                <span className="text-[10px] text-stone-400">{t('schemes.may_match')}</span>
              </div>
            </div>

            <p className="mt-2 text-sm text-foreground">{s.purpose}</p>

            <div className="mt-3 grid gap-2 text-sm">
              <div><span className="font-semibold">✅ {t('schemes.eligibility')}:</span> {s.eligibility}</div>
              <div><span className="font-semibold">🎁 {t('schemes.benefits')}:</span> {s.benefits}</div>
              <div>
                <span className="font-semibold">📄 {t('schemes.docs')}:</span>{' '}
                {(s.required_documents || []).join(', ')}
              </div>
              <div><span className="font-semibold">📋 {t('schemes.process')}:</span> {s.application_process}</div>
              <div className="text-xs text-muted-foreground">
                {t('schemes.source')}: <a className="text-primary-600 underline" href={s.official_source} target="_blank" rel="noreferrer">{s.official_source}</a>
                {' • '}{t('schemes.last_verified')}: {s.last_verified_date?.slice(0, 10)}
                {s.needs_verification && ' • ⚠️ ' + t('schemes.verify')}
              </div>
            </div>

            {s.match_reasons?.length > 0 && (
              <div className="mt-2 flex flex-wrap gap-1.5">
                {s.match_reasons.slice(0, 4).map((r, i) => (
                  <span key={i} className="chip bg-muted text-foreground">{r}</span>
                ))}
              </div>
            )}
            <div className="mt-2 text-[11px] text-stone-400">{s.disclaimer}</div>
          </div>
        ))
      )}
    </div>
  )
}
