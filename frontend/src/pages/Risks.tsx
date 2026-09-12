import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { api } from '../api/client'
import { LoadingCard } from '../components/Spinner'
import { ErrorState } from '../components/ErrorState'
import { SeverityChip } from '../components/ScoreRing'

export default function Risks() {
  const { t } = useTranslation()

  const { data: business } = useQuery({
    queryKey: ['my-business'],
    queryFn: async () => (await api.get('/business/me')).data,
  })
  const bizId = business?.exists && business.id > 0 ? business.id : null

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['risks', bizId],
    queryFn: async () => (await api.get(`/business/${bizId}/risks`)).data,
    enabled: !!bizId,
  })

  if (!bizId) return <ErrorState message={t('dashboard.no_business')} />
  if (isLoading) return <LoadingCard />
  if (error) return <ErrorState onRetry={refetch} />

  const risks = data?.risks || []

  return (
    <div className="max-w-3xl mx-auto space-y-4">
      <div className="flex items-center justify-between flex-wrap gap-2">
        <h1 className="text-xl font-bold">{t('risks.title')}</h1>
        {data?.overall_level && <SeverityChip severity={data.overall_level} />}
      </div>

      {risks.length === 0 ? (
        <ErrorState message={t('risks.no_risks')} />
      ) : (
        risks.map((r: {
          title: string; category: string; probability: number; impact: number
          score: number; severity: string; explanation: string; mitigation: string; data_basis: string
        }, i: number) => (
          <div key={i} className="card">
            <div className="flex items-start justify-between gap-2 flex-wrap">
              <div>
                <span className="chip bg-muted text-muted-foreground mr-2">{r.category}</span>
                <span className="font-bold">{r.title}</span>
              </div>
              <div className="flex items-center gap-2">
                <span className="text-sm font-bold">Score {r.score}</span>
                <SeverityChip severity={r.severity} />
              </div>
            </div>
            <div className="mt-2 grid grid-cols-2 gap-2 text-xs text-muted-foreground">
              <div>{t('risks.probability')}: {r.probability}/5</div>
              <div>{t('risks.impact')}: {r.impact}/5</div>
            </div>
            <p className="mt-2 text-sm text-foreground"><b>{t('risks.explanation')}:</b> {r.explanation}</p>
            <p className="mt-1 text-sm text-primary-700"><b>{t('risks.mitigation')}:</b> {r.mitigation}</p>
            <div className="mt-2 text-[11px] text-stone-400">Basis: {r.data_basis}</div>
          </div>
        ))
      )}
    </div>
  )
}
