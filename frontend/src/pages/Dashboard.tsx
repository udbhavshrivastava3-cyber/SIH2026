import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { Link, useNavigate } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, LineChart, Line,
} from 'recharts'
import {
  ArrowRight, Wallet, Activity, ArrowUpRight, ArrowDownRight, Minus,
  Send, MapPin, CheckCircle2,
} from 'lucide-react'
import { api, friendlyError } from '../api/client'
import { useAuth } from '../context/AuthContext'
import { useBusiness } from '../context/BusinessContext'
import { ScoreRing, SeverityChip } from '../components/ScoreRing'
import { LoadingCard } from '../components/Spinner'
import { ErrorState, EmptyState } from '../components/ErrorState'
import MapPicker, { type MapMarker } from '../components/MapPicker'
import { inr } from '../utils/format'
import { getLanguage } from '../i18n'

const CHART_BAR = 'var(--chart-1)'
const CHART_BAR_2 = 'var(--chart-3)'
const CHART_LINE = 'var(--chart-1)'
const CHART_LINE_2 = 'var(--chart-3)'

const QUICK_PROMPTS = [0, 1, 5]

export default function Dashboard() {
  const { t } = useTranslation()
  const qc = useQueryClient()
  const { fullName } = useAuth()
  const navigate = useNavigate()
  const { business, bizId } = useBusiness()
  const lang = getLanguage()

  const hasBusiness = bizId > 0

  const { data: scores, isLoading: scoresLoading, error: scoresError, refetch: refetchScores } = useQuery({
    queryKey: ['health-score', bizId],
    queryFn: async () => (await api.get(`/business/${bizId}/health-score`)).data,
    enabled: hasBusiness,
  })

  const { data: fin } = useQuery({
    queryKey: ['financials-latest', bizId],
    queryFn: async () => (await api.get(`/business/${bizId}/financials/latest`)).data,
    enabled: hasBusiness,
  })

  const { data: trends } = useQuery({
    queryKey: ['trends', bizId],
    queryFn: async () => (await api.get(`/business/${bizId}/trends`)).data,
    enabled: hasBusiness,
  })

  const { data: schemesData } = useQuery({
    queryKey: ['schemes', bizId],
    queryFn: async () => (await api.get(`/business/${bizId}/schemes`)).data,
    enabled: hasBusiness,
  })

  const { data: planData } = useQuery({
    queryKey: ['action-plan', bizId],
    queryFn: async () => (await api.get(`/business/${bizId}/action-plan`)).data,
    enabled: hasBusiness,
  })

  const { data: risksData } = useQuery({
    queryKey: ['risks', bizId],
    queryFn: async () => (await api.get(`/business/${bizId}/risks`)).data,
    enabled: hasBusiness,
  })

  // Map data: persisted business coordinates + competitor pins (Market page
  // shares the same data via query keys, so both stay in sync).
  const { data: fullBiz } = useQuery({
    queryKey: ['business-detail', bizId],
    queryFn: async () => (await api.get(`/business/${bizId}`)).data,
    enabled: hasBusiness,
  })
  const { data: comps } = useQuery({
    queryKey: ['competitors', bizId],
    queryFn: async () => (await api.get(`/business/${bizId}/competitors`)).data,
    enabled: hasBusiness,
  })
  const saveMapPin = useMutation({
    mutationFn: async ({ lat, lon }: { lat: number; lon: number }) =>
      (await api.put(`/geo/business/${bizId}/location`, { latitude: lat, longitude: lon })).data,
    onSuccess: () => {
      setPinJustSaved(true)
      qc.invalidateQueries({ queryKey: ['business-detail'] })
      setTimeout(() => setPinJustSaved(false), 2500)
    },
  })
  const [pinJustSaved, setPinJustSaved] = useState(false)

  if (!hasBusiness) {
    return (
      <div className="mx-auto max-w-lg">
        <h1 className="text-2xl font-bold tracking-tight">
          {t('dashboard.title', { name: (fullName || '').split(' ')[0] })}
        </h1>
        <p className="mt-1 text-base text-muted-foreground">{t('app.tagline')}</p>
        <div className="mt-5">
          <EmptyState icon="🌱" message={t('dashboard.no_business')} />
        </div>
        <button className="btn-primary mt-4 w-full" onClick={() => navigate('/onboarding')}>
          {t('dashboard.start_onboarding')}
        </button>
      </div>
    )
  }

  const nextAction = planData?.items?.find((i: { is_done?: boolean }) => !i.is_done)
  const projection = fin?.projection
  const trendsMetrics = trends?.metrics || {}
  const hasHistory = trends?.has_history === true

  const trendFor = (key: string) => trendsMetrics[key] as
    | { direction: string; change_pct: number | null }
    | undefined

  function TrendBadge({ metric, invert = false }: { metric: string; invert?: boolean }) {
    const tr = trendFor(metric)
    if (!tr || !hasHistory) return null
    const up = tr.direction === 'up'
    const good = invert ? !up : up
    const Icon = up ? ArrowUpRight : tr.direction === 'down' ? ArrowDownRight : Minus
    return (
      <span
        className={`chip ${good ? 'bg-success/10 text-success' : 'bg-destructive/10 text-destructive'} gap-0.5`}
        title={t('trends.vs_previous')}
      >
        <Icon size={12} />
        {tr.change_pct != null ? `${Math.abs(tr.change_pct)}%` : tr.direction === 'flat' ? '=' : ''}
      </span>
    )
  }

  const firstName = (fullName || '').split(' ')[0]

  const snapshot = projection
    ? [
        { name: t('financials.monthly_revenue'), value: projection.monthly_revenue, fill: CHART_BAR },
        { name: t('financials.net_profit'), value: projection.net_profit, fill: CHART_BAR_2 },
        { name: t('financials.fixed_costs'), value: projection.fixed_costs, fill: 'var(--chart-4)' },
        { name: t('financials.variable_costs'), value: projection.variable_costs, fill: 'var(--chart-5)' },
      ]
    : []

  const history = (trends?.history || []).map((h: { at: string; monthly_revenue: number; net_profit: number }) => ({
    at: (h.at || '').slice(0, 10),
    revenue: h.monthly_revenue,
    profit: h.net_profit,
  }))

  return (
    <div className="space-y-5">
      {/* Page header */}
      <div className="flex items-start justify-between flex-wrap gap-2">
        <div>
          <h1>{t('dashboard.title', { name: firstName })}</h1>
          <p className="mt-0.5 text-base text-muted-foreground">{t('dashboard.overview_sub')}</p>
        </div>
        {business?.is_demo && (
          <span className="chip bg-saffron-500/12 text-saffron-600 ring-1 ring-saffron-500/25 dark:text-saffron-400">
            {t('common.demo_badge')}
          </span>
        )}
      </div>

      {scoresError && <ErrorState message={friendlyError(scoresError)} onRetry={refetchScores} />}

      {/* Score cards */}
      {scoresLoading ? (
        <LoadingCard />
      ) : scores ? (
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          {[
            <ScoreRing key="h" score={scores.health?.score} label={t('dashboard.health_score')} size={92} />,
            <ScoreRing key="m" score={scores.market_score} label={t('dashboard.market_opportunity')} size={92} />,
            <ScoreRing key="l" score={scores.loan?.score ?? null} label={t('dashboard.loan_readiness')} size={92} />,
            <div key="r" className="flex flex-col items-center justify-center gap-2">
              <SeverityChip severity={scores.risk_level} />
              <div className="text-xs font-medium text-muted-foreground text-center">{t('dashboard.risk_level')}</div>
            </div>,
          ].map((node, i) => (
            <div key={i} className="card card-hover flex items-center justify-center py-4">{node}</div>
          ))}
        </div>
      ) : null}

      {/* Metric row with trends */}
      {projection && (
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-5">
          {[
            { label: t('dashboard.monthly_sales'), value: inr(projection.monthly_revenue), metric: 'monthly_revenue' },
            { label: t('dashboard.monthly_profit'), value: inr(projection.net_profit), metric: 'net_profit', invert: projection.net_profit < 0 },
            { label: t('dashboard.profit_margin'), value: `${projection.profit_margin}%`, metric: 'profit_margin' },
            { label: t('dashboard.break_even'), value: `${Math.round(projection.break_even_units)}`, sub: t('dashboard.units_month'), metric: null },
            { label: t('dashboard.roi'), value: `${projection.roi_pct}%`, metric: null },
          ].map((m) => (
            <div key={m.label} className="card card-hover py-4">
              <div className="flex items-start justify-between gap-1">
                <div className="stat-label">{m.label}</div>
                {m.metric && <TrendBadge metric={m.metric} invert={m.invert} />}
              </div>
              <div className="stat-value mt-1">
                {m.value}
                {m.sub && <span className="ml-1 text-sm font-medium text-muted-foreground">{m.sub}</span>}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Charts row */}
      {projection && (
        <div className="grid gap-4 lg:grid-cols-5">
          <div className="card lg:col-span-3">
            <div className="mb-3 flex items-center gap-3">
              <div className="icon-tile bg-primary/10 text-primary">
                <Wallet size={18} />
              </div>
              <h2 className="text-base font-semibold">{t('dashboard.financial_snapshot')}</h2>
            </div>
            <div style={{ height: 200 }}>
              <ResponsiveContainer>
                <BarChart data={snapshot} layout="vertical" margin={{ left: 8, right: 16 }}>
                  <CartesianGrid strokeDasharray="3 3" horizontal={false} className="stroke-border" />
                  <XAxis type="number" hide />
                  <YAxis dataKey="name" type="category" width={110} fontSize={12} className="fill-muted-foreground" />
                  <Tooltip formatter={(v) => inr(Number(v))} />
                  <Bar dataKey="value" radius={[0, 6, 6, 0]} barSize={18} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="card lg:col-span-2">
            <div className="mb-3 flex items-center gap-3">
              <div className="icon-tile bg-primary/10 text-primary">
                <Activity size={18} />
              </div>
              <h2 className="text-base font-semibold">{t('trends.vs_previous')}</h2>
            </div>
            {history.length >= 2 ? (
              <div style={{ height: 200 }}>
                <ResponsiveContainer>
                  <LineChart data={history}>
                    <CartesianGrid strokeDasharray="3 3" className="stroke-border" />
                    <XAxis dataKey="at" fontSize={11} />
                    <YAxis fontSize={11} tickFormatter={(v) => `${Math.round(v / 1000)}k`} />
                    <Tooltip formatter={(v) => inr(Number(v))} />
                    <Line type="monotone" dataKey="revenue" stroke={CHART_LINE} strokeWidth={2} dot={false} name={t('dashboard.monthly_sales')} />
                    <Line type="monotone" dataKey="profit" stroke={CHART_LINE_2} strokeWidth={2} dot={false} name={t('dashboard.monthly_profit')} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <div className="flex h-[200px] items-center justify-center px-4 text-center text-sm text-muted-foreground">
                {t('dashboard.no_trend_history')}
              </div>
            )}
          </div>
        </div>
      )}

      {/* Market Map — same live map as the Market page */}
      <div className="card">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-3">
            <div className="icon-tile bg-primary/10 text-primary">
              <MapPin size={18} />
            </div>
            <div>
              <h2 className="text-base font-semibold">{t('dashboard.map_title')}</h2>
              <p className="text-sm text-muted-foreground">{t('dashboard.map_sub')}</p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            {pinJustSaved && (
              <span className="chip bg-success/10 text-success"><CheckCircle2 size={12} className="mr-1" />{t('dashboard.map_saved')}</span>
            )}
            {(fullBiz?.latitude != null && fullBiz?.longitude != null) && !pinJustSaved && (
              <span className="chip bg-primary/10 text-primary">📍 {t('market.map_location_saved')}</span>
            )}
            <button className="btn-secondary !py-2" onClick={() => navigate('/market')}>
              {t('dashboard.map_open_market')} <ArrowRight size={15} />
            </button>
          </div>
        </div>
        <div className="mt-3">
          <MapPicker
            height={300}
            lat={fullBiz?.latitude ?? null}
            lon={fullBiz?.longitude ?? null}
            onPick={(lat, lon) => saveMapPin.mutate({ lat, lon })}
            markers={((comps || []) as { id: number; name: string; latitude?: number | null; longitude?: number | null }[])
              .filter((c) => c.latitude != null && c.longitude != null)
              .map((c) => ({ lat: c.latitude as number, lon: c.longitude as number,
                             label: `${c.name} — ${t('market.competitor_pin')}`, kind: 'competitor' as const }))}
          />
        </div>
        {((comps || []) as { latitude?: number | null }[]).filter((c) => c.latitude != null).length === 0 && (
          <p className="mt-2 text-sm text-muted-foreground">
            {t('dashboard.map_no_competitors')}{" "}
            <Link to="/market" className="font-semibold text-primary hover:underline">{t('market.add_competitor')}</Link>
          </p>
        )}
      </div>

      {/* AI advisor strip — quick prompts wired to the real advisor */}
      <div className="card flex flex-wrap items-center gap-2">
        <span className="chip bg-primary !py-1.5 !px-3 text-primary-foreground">
          <Send size={12} className="mr-1" /> {t('dashboard.ai_advisor')}:
        </span>
        {QUICK_PROMPTS.map((i) => (
          <button
            key={i}
            className="chip border bg-card !py-1.5 !px-3 text-foreground transition-colors hover:border-primary/40 hover:bg-muted"
            onClick={() => navigate('/advisor', { state: { prompt: t(`advisor.suggestions.${i}`, { lng: lang }) } })}
          >
            {t(`advisor.suggestions.${i}`, { lng: lang })}
          </button>
        ))}
        <Link to="/advisor" className="chip bg-muted !py-1.5 !px-3 text-foreground">
          {t('dashboard.ask_button')}
        </Link>
      </div>

      {/* Next action + top risk */}
      <div className="grid gap-4 md:grid-cols-2">
        {nextAction && (
          <div className="card card-hover border-l-4 border-l-primary">
            <div className="flex items-center justify-between">
              <h2 className="text-base font-semibold">{t('dashboard.next_action')}</h2>
              <span className="chip bg-primary/10 text-primary">{nextAction.timeframe}</span>
            </div>
            <p className="mt-2 font-medium leading-snug">{nextAction.title}</p>
            <p className="mt-1 text-sm text-muted-foreground">{nextAction.measurable}</p>
            <Link to="/action-plan" className="mt-3 inline-flex items-center gap-1 text-sm font-semibold text-primary hover:gap-2 transition-all">
              {t('action_plan.title')} <ArrowRight size={14} />
            </Link>
          </div>
        )}
        {risksData?.risks?.[0] && (
          <div className="card card-hover border-l-4 border-l-destructive">
            <div className="flex items-center justify-between">
              <h2 className="text-base font-semibold">{t('dashboard.top_risk')}</h2>
              <SeverityChip severity={scores?.risk_level || risksData.overall_level} />
            </div>
            <p className="mt-2 font-medium leading-snug">{risksData.risks[0].title}</p>
            <p className="mt-1 text-sm text-muted-foreground">{risksData.risks[0].mitigation}</p>
            <Link to="/risks" className="mt-3 inline-flex items-center gap-1 text-sm font-semibold text-primary hover:gap-2 transition-all">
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
              <div key={s.id} className="flex items-center justify-between rounded-lg border bg-card px-3 py-2.5 transition-colors hover:bg-muted/50">
                <span className="text-sm font-medium">{s.name}</span>
                <span className="chip bg-primary/10 text-primary">
                  {t('schemes.match')} {Math.round(s.match_score)}
                </span>
              </div>
            ))}
          </div>
          <Link to="/schemes" className="mt-3 inline-flex items-center gap-1 text-sm font-semibold text-primary hover:gap-2 transition-all">
            {t('schemes.title')} <ArrowRight size={14} />
          </Link>
        </div>
      )}
    </div>
  )
}
