import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { ShieldAlert } from 'lucide-react'
import { api } from '../api/client'
import { LoadingCard } from '../components/Spinner'
import { ErrorState } from '../components/ErrorState'
import { SeverityChip } from '../components/ScoreRing'
import { useBusiness } from '../context/BusinessContext'

const SEV_BAR: Record<string, string> = {
  LOW: 'border-l-success',
  MEDIUM: 'border-l-saffron-500',
  'MEDIUM-HIGH': 'border-l-saffron-600',
  HIGH: 'border-l-destructive',
}

function Meter({ value, max = 5, label }: { value: number; max?: number; label: string }) {
  const pctVal = Math.max(0, Math.min(100, (value / max) * 100))
  return (
    <div>
      <div className="mb-1 flex justify-between text-xs font-medium">
        <span className="text-muted-foreground">{label}</span>
        <span>{value}/{max}</span>
      </div>
      <div className="h-1.5 rounded-full bg-muted">
        <div className="h-1.5 rounded-full bg-primary" style={{ width: `${pctVal}%` }} />
      </div>
    </div>
  )
}

export default function Risks() {
  const { t } = useTranslation()
  const { bizId } = useBusiness()

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['risks', bizId],
    queryFn: async () => (await api.get(`/business/${bizId}/risks`)).data,
    enabled: bizId > 0,
  })

  if (bizId === 0) return <ErrorState message={t('dashboard.no_business')} />
  if (isLoading) return <LoadingCard />
  if (error) return <ErrorState onRetry={refetch} />

  const risks = data?.risks || []

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between flex-wrap gap-2">
        <div className="flex items-center gap-3">
          <div className="icon-tile bg-destructive/10 text-destructive">
            <ShieldAlert size={19} />
          </div>
          <h1>{t('risks.title')}</h1>
        </div>
        {data?.overall_level && (
          <div className="flex items-center gap-2">
            <span className="text-sm font-medium text-muted-foreground">{t('risks.overall')}:</span>
            <SeverityChip severity={data.overall_level} />
          </div>
        )}
      </div>

      {risks.length === 0 ? (
        <ErrorState message={t('risks.no_risks')} />
      ) : (
        <div className="grid gap-3 lg:grid-cols-2">
          {risks.map((r: {
            title: string; category: string; probability: number; impact: number
            score: number; severity: string; explanation: string; mitigation: string; data_basis: string
          }, i: number) => (
            <div key={i} className={`card card-hover border-l-4 ${SEV_BAR[r.severity] || 'border-l-border'}`}>
              <div className="flex items-start justify-between gap-2 flex-wrap">
                <div>
                  <span className="chip bg-muted text-muted-foreground mr-2">{r.category}</span>
                  <span className="font-semibold">{r.title}</span>
                </div>
                <div className="flex items-center gap-2">
                  <span className="text-sm font-bold tabular-nums">{t('risks.score')} {r.score}</span>
                  <SeverityChip severity={r.severity} />
                </div>
              </div>
              <div className="mt-3 grid grid-cols-2 gap-3">
                <Meter value={r.probability} label={t('risks.probability')} />
                <Meter value={r.impact} label={t('risks.impact')} />
              </div>
              <p className="mt-3 text-sm text-foreground">
                <b>{t('risks.explanation')}:</b> {r.explanation}
              </p>
              <p className="mt-1.5 rounded-lg bg-primary/5 px-3 py-2 text-sm text-primary">
                <b>{t('risks.mitigation')}:</b> {r.mitigation}
              </p>
              <div className="mt-2 text-xs text-muted-foreground">{r.data_basis}</div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
