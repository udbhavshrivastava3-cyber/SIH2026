import { useQuery } from '@tanstack/react-query'
import { Link, useNavigate } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid,
} from 'recharts'
import { ArrowRight, Wallet } from 'lucide-react'
import { api, friendlyError } from '../api/client'
import { useAuth } from '../context/AuthContext'
import { ScoreRing, SeverityChip } from '../components/ScoreRing'
import { LoadingCard } from '../components/Spinner'
import { ErrorState, EmptyState } from '../components/ErrorState'
import { inr } from '../utils/format'

export default function Dashboard() {
  const { t } = useTranslation()
  const { fullName } = useAuth()
  const navigate = useNavigate()

  const { data: business } = useQuery({
    queryKey: ['my-business'],
    queryFn: async () => (await api.get('/business/me')).data,
  })

  const hasBusiness = business?.exists && business.id > 0

  const { data: scores, isLoading: scoresLoading, error: scoresError, refetch: refetchScores } = useQuery({
    queryKey: ['health-score', business?.id],
    queryFn: async () => (await api.get(`/business/${business.id}/health-score`)).data,
    enabled: !!hasBusiness,
  })

  const { data: fin } = useQuery({
    queryKey: ['financials-latest', business?.id],
    queryFn: async () => (await api.get(`/business/${business.id}/financials/latest`)).data,
    enabled: !!hasBusiness,
  })

  const { data: schemesData } = useQuery({
    queryKey: ['schemes', business?.id],
    queryFn: async () => (await api.get(`/business/${business.id}/schemes`)).data,
    enabled: !!hasBusiness,
  })

  const { data: planData } = useQuery({
    queryKey: ['action-plan', business?.id],
    queryFn: async () => (await api.get(`/business/${business.id}/action-plan`)).data,
    enabled: !!hasBusiness,
  })

  const { data: risksData } = useQuery({
    queryKey: ['risks', business?.id],
    queryFn: async () => (await api.get(`/business/${business.id}/risks`)).data,
    enabled: !!hasBusiness,
  })

  if (!hasBusiness) {
    return (
      <div className="mx-auto max-w-lg">
        <h1 className="text-2xl font-bold tracking-tight">
          {t('dashboard.title', { name: (fullName || '').split(' ')[0] })}
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">{t('app.tagline')}</p>
        <div className="mt-5">
          <EmptyState icon="🌱" message={t('dashboard.no_business')} />
        </div>
        <button className="btn-primary mt-4 w-full" onClick={() => navigate('/onboarding')}>
          {t('dashboard.start_onboarding')}
        </button>
      </div>
    )
  }

  const nextAction = planData?.items?.[0]
  const projection = fin?.projection
  const snapshot = projection
    ? [
        { name: t('financials.monthly_revenue'), value: projection.monthly_revenue },
        { name: t('financials.net_profit'), value: projection.net_profit },
        { name: t('financials.fixed_costs'), value: projection.fixed_costs },
        { name: t('financials.variable_costs'), value: projection.variable_costs },
      ]
    : []

  return (
    <div className="mx-auto max-w-3xl space-y-5">
      {/* Page header */}
      <div className="flex items-center justify-between flex-wrap gap-2">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">
            {t('dashboard.title', { name: (fullName || '').split(' ')[0] })}
          </h1>
          <p className="mt-0.5 text-sm text-muted-foreground">{t('app.tagline')}</p>
        </div>
        {business.is_demo && (
          <span className="chip bg-saffron-500/12 text-amber-700 dark:text-saffron-400 ring-1 ring-amber-500/25">
            {t('common.demo_badge')}
          </span>
        )}
      </div>

      {scoresError && <ErrorState message={friendlyError(scoresError)} onRetry={refetchScores} />}

      {/* KPI scores */}
      {scoresLoading ? (
        <LoadingCard />
      ) : scores ? (
        <div className="card card-hover">
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <ScoreRing score={scores.health?.score} label={t('dashboard.health_score')} />
            <ScoreRing score={scores.market_score} label={t('dashboard.market_opportunity')} />
            <ScoreRing score={scores.loan?.score ?? null} label={t('dashboard.loan_readiness') + (scores.loan == null ? '' : '')} />
            <div className="flex flex-col items-center justify-center gap-2">
              <SeverityChip severity={scores.risk_level} />
              <div className="text-xs font-medium text-muted-foreground text-center">{t('dashboard.risk_level')}</div>
            </div>
          </div>
        </div>
      ) : null}

      {/* Financial snapshot */}
      {projection ? (
        <div className="card card-hover">
          <div className="mb-3 flex items-center gap-3">
            <div className="icon-tile bg-emerald-500/10 text-emerald-600 dark:text-emerald-400">
              <Wallet size={18} />
            </div>
            <h2 className="font-semibold">{t('dashboard.financial_snapshot')}</h2>
          </div>
          <div style={{ height: 190 }}>
            <ResponsiveContainer>
              <BarChart data={snapshot} layout="vertical" margin={{ left: 8, right: 16 }}>
                <CartesianGrid strokeDasharray="3 3" horizontal={false} className="stroke-border" />
                <XAxis type="number" hide />
                <YAxis dataKey="name" type="category" width={110} fontSize={11} className="fill-muted-foreground" />
                <Tooltip formatter={(v) => inr(Number(v))} />
                <Bar dataKey="value" fill="#16a34a" radius={[0, 8, 8, 0]} barSize={18} />
              </BarChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-3 grid grid-cols-2 gap-3">
            <div className="rounded-xl bg-muted/60 px-3 py-2.5">
              <div className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">Break-even</div>
              <div className="stat-value mt-0.5">{projection.break_even_units} <span className="text-sm font-medium text-muted-foreground">units/mo</span></div>
            </div>
            <div className="rounded-xl bg-muted/60 px-3 py-2.5">
              <div className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">ROI</div>
              <div className="stat-value mt-0.5">{projection.roi_pct}%</div>
            </div>
          </div>
        </div>
      ) : (
        <div className="card text-center">
          <p className="mb-4 text-muted-foreground">{t('reports.need_financials')}</p>
          <Link to="/financials" className="btn-primary">{t('financials.enter_numbers')}</Link>
        </div>
      )}

      {/* Next action + top risk */}
      <div className="grid md:grid-cols-2 gap-4">
        {nextAction && (
          <div className="card card-hover border-l-4 border-l-primary-500">
            <div className="flex items-center justify-between">
              <h2 className="font-semibold">{t('dashboard.next_action')}</h2>
              <span className="chip bg-primary-500/12 text-primary-700 dark:text-primary-300">{nextAction.timeframe}</span>
            </div>
            <p className="mt-2 font-medium leading-snug">{nextAction.title}</p>
            <p className="mt-1 text-sm text-muted-foreground">{nextAction.measurable}</p>
            <Link to="/action-plan" className="mt-3 inline-flex items-center gap-1 text-sm font-semibold text-primary-600 hover:gap-2 transition-all dark:text-primary-300">
              {t('action_plan.title')} <ArrowRight size={14} />
            </Link>
          </div>
        )}
        {risksData?.risks?.[0] && (
          <div className="card card-hover border-l-4 border-l-red-400">
            <div className="flex items-center justify-between">
              <h2 className="font-semibold">{t('risks.overall')}</h2>
              <SeverityChip severity={scores?.risk_level || risksData.overall_level} />
            </div>
            <p className="mt-2 font-medium leading-snug">{risksData.risks[0].title}</p>
            <p className="mt-1 text-sm text-muted-foreground">{risksData.risks[0].mitigation}</p>
            <Link to="/risks" className="mt-3 inline-flex items-center gap-1 text-sm font-semibold text-primary-600 hover:gap-2 transition-all dark:text-primary-300">
              {t('risks.title')} <ArrowRight size={14} />
            </Link>
          </div>
        )}
      </div>

      {/* Schemes */}
      {schemesData?.schemes?.length > 0 && (
        <div className="card card-hover">
          <h2 className="section-title mb-3">{t('dashboard.recommended_schemes')}</h2>
          <div className="space-y-2">
            {schemesData.schemes.slice(0, 3).map((s: { id: number; name: string; match_score: number }) => (
              <div key={s.id} className="flex items-center justify-between rounded-xl border bg-card px-3 py-2.5 transition-colors hover:bg-muted/50">
                <span className="text-sm font-medium">{s.name}</span>
                <span className="chip bg-primary-500/12 text-primary-700 dark:text-primary-300">
                  {t('schemes.match')} {Math.round(s.match_score)}
                </span>
              </div>
            ))}
          </div>
          <Link to="/schemes" className="mt-3 inline-flex items-center gap-1 text-sm font-semibold text-primary-600 hover:gap-2 transition-all dark:text-primary-300">
            {t('schemes.title')} <ArrowRight size={14} />
          </Link>
        </div>
      )}
    </div>
  )
}
