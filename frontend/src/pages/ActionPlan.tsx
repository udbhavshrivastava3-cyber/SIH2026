import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { api } from '../api/client'
import { LoadingCard } from '../components/Spinner'
import { ErrorState } from '../components/ErrorState'

const TIMEFRAMES = ['TODAY', 'THIS WEEK', 'THIS MONTH', 'NEXT 3 MONTHS', 'NEXT 6 MONTHS']

export default function ActionPlan() {
  const { t } = useTranslation()
  const qc = useQueryClient()

  const { data: business } = useQuery({
    queryKey: ['my-business'],
    queryFn: async () => (await api.get('/business/me')).data,
  })
  const bizId = business?.exists && business.id > 0 ? business.id : null

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['action-plan', bizId],
    queryFn: async () => (await api.get(`/business/${bizId}/action-plan`)).data,
    enabled: !!bizId,
  })

  if (!bizId) return <ErrorState message={t('dashboard.no_business')} />
  if (isLoading) return <LoadingCard />
  if (error) return <ErrorState onRetry={refetch} />

  const items = data?.items || []
  const byFrame = TIMEFRAMES.map((f) => ({
    frame: f,
    items: items.filter((i: { timeframe: string }) => i.timeframe === f),
  })).filter((g) => g.items.length > 0)

  return (
    <div className="max-w-3xl mx-auto space-y-4">
      <div className="flex items-center justify-between flex-wrap gap-2">
        <h1 className="text-xl font-bold">{t('action_plan.title')}</h1>
      </div>

      {byFrame.length === 0 ? (
        <ErrorState message={t('dashboard.no_business')} />
      ) : (
        byFrame.map((g) => (
          <div key={g.frame} className="card">
            <h2 className="font-bold mb-2 text-primary-700">{g.frame}</h2>
            <div className="space-y-2">
              {g.items.map((it: { title: string; description?: string; measurable?: string }, i: number) => (
                <div key={i} className="rounded-xl border border-stone-100 p-3">
                  <div className="font-semibold text-sm">✅ {it.title}</div>
                  {it.description && <p className="text-sm text-stone-600 mt-1">{it.description}</p>}
                  {it.measurable && (
                    <p className="text-xs text-stone-400 mt-1">
                      <b>{t('action_plan.measurable')}:</b> {it.measurable}
                    </p>
                  )}
                </div>
              ))}
            </div>
          </div>
        ))
      )}
    </div>
  )
}
