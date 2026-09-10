import { useQuery } from '@tanstack/react-query'
import { Link, useNavigate } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid,
} from 'recharts'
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
      <div className="max-w-lg mx-auto">
        <h1 className="text-xl font-bold mb-4">{t('dashboard.title', { name: (fullName || '').split(' ')[0] })}</h1>
        <EmptyState icon="🌱" message={t('dashboard.no_business')} />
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
    <div className="max-w-3xl mx-auto space-y-5">
      <div className="flex items-center justify-between flex-wrap gap-2">
        <h1 className="text-xl font-bold">{t('dashboard.title', { name: (fullName || '').split(' ')[0] })}</h1>
        {business.is_demo && (
          <span className="chip bg-amber-100 text-amber-700">{t('common.demo_badge')}</span>
        )}
      </div>

      {scoresError && <ErrorState message={friendlyError(scoresError)} onRetry={refetchScores} />}

      {/* Scores */}
      {scoresLoading ? (
        <LoadingCard />
      ) : scores ? (
        <div className="card">
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <ScoreRing score={scores.health?.score} label={t('dashboard.health_score')} />
            <ScoreRing score={scores.market_score} label={t('dashboard.market_opportunity')} />
            <ScoreRing score={scores.loan?.score ?? null} label={t('dashboard.loan_readiness')} />
            <div className="flex flex-col items-center justify-center">
              <SeverityChip severity={scores.risk_level} />
              <div className="mt-2 text-xs text-stone-500 text-center">{t('dashboard.risk_level')}</div>
            </div>
          </div>
        </div>
      ) : null}

      {/* Financial snapshot */}
      {projection ? (
        <div className="card">
          <h2 className="font-semibold mb-2">{t('dashboard.financial_snapshot')}</h2>
          <div style={{ height: 180 }}>
            <ResponsiveContainer>
              <BarChart data={snapshot} layout="vertical" margin={{ left: 8, right: 16 }}>
                <CartesianGrid strokeDasharray="3 3" horizontal={false} />
                <XAxis type="number" hide />
                <YAxis dataKey="name" type="category" width={110} fontSize={11} />
                <Tooltip formatter={(v) => inr(Number(v))} />
                <Bar dataKey="value" fill="#16a34a" radius={[0, 6, 6, 0]} barSize={16} />
              </BarChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-2 grid grid-cols-2 gap-2 text-sm">
            <div>Break-even: <b>{projection.break_even_units}</b> units/mo</div>
            <div>ROI: <b>{projection.roi_pct}%</b></div>
          </div>
        </div>
      ) : (
        <div className="card text-center">
          <p className="text-stone-600 mb-3">{t('reports.need_financials')}</p>
          <Link to="/financials" className="btn-primary">{t('financials.enter_numbers')}</Link>
        </div>
      )}

      {/* Next action + top risk */}
      <div className="grid md:grid-cols-2 gap-4">
        {nextAction && (
          <div className="card border-l-4 border-l-primary-500">
            <h2 className="font-semibold mb-1">{t('dashboard.next_action')}</h2>
            <div className="chip bg-primary-100 text-primary-700 mb-2">{nextAction.timeframe}</div>
            <p className="font-medium">{nextAction.title}</p>
            <p className="text-sm text-stone-500 mt-1">{nextAction.measurable}</p>
            <Link to="/action-plan" className="mt-2 inline-block text-sm font-semibold text-primary-600">
              {t('action_plan.title')} →
            </Link>
          </div>
        )}
        {risksData?.risks?.[0] && (
          <div className="card border-l-4 border-l-red-400">
            <h2 className="font-semibold mb-1">{t('risks.overall')}: <SeverityChip severity={scores?.risk_level || risksData.overall_level} /></h2>
            <p className="font-medium">{risksData.risks[0].title}</p>
            <p className="text-sm text-stone-500 mt-1">{risksData.risks[0].mitigation}</p>
            <Link to="/risks" className="mt-2 inline-block text-sm font-semibold text-primary-600">
              {t('risks.title')} →
            </Link>
          </div>
        )}
      </div>

      {/* Schemes */}
      {schemesData?.schemes?.length > 0 && (
        <div className="card">
          <h2 className="font-semibold mb-3">{t('dashboard.recommended_schemes')}</h2>
          <div className="space-y-2">
            {schemesData.schemes.slice(0, 3).map((s: { id: number; name: string; match_score: number }) => (
              <div key={s.id} className="flex items-center justify-between rounded-xl border border-stone-100 px-3 py-2">
                <span className="text-sm font-medium">{s.name}</span>
                <span className="chip bg-primary-100 text-primary-700">{t('schemes.match')} {Math.round(s.match_score)}</span>
              </div>
            ))}
          </div>
          <Link to="/schemes" className="mt-3 inline-block text-sm font-semibold text-primary-600">
            {t('schemes.title')} →
          </Link>
        </div>
      )}
    </div>
  )
}
