import { useEffect, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, LineChart, Line, Legend,
} from 'recharts'
import { api, friendlyError } from '../api/client'
import { LoadingCard } from '../components/Spinner'
import { ErrorState } from '../components/ErrorState'
import { ScoreRing } from '../components/ScoreRing'
import { inr } from '../utils/format'

const FIELDS: { key: string; keyT: string }[] = [
  { key: 'initial_investment', keyT: 'initial_investment' },
  { key: 'equipment', keyT: 'equipment' },
  { key: 'rent', keyT: 'rent' },
  { key: 'raw_materials', keyT: 'raw_materials' },
  { key: 'labor', keyT: 'labor' },
  { key: 'transportation', keyT: 'transportation' },
  { key: 'utilities', keyT: 'utilities' },
  { key: 'packaging', keyT: 'packaging' },
  { key: 'marketing', keyT: 'marketing' },
  { key: 'other_expenses', keyT: 'other_expenses' },
  { key: 'selling_price', keyT: 'selling_price' },
  { key: 'units_sold', keyT: 'units_sold' },
]

interface FinResult {
  monthly_revenue: number
  fixed_costs: number
  variable_costs: number
  net_profit: number
  profit_margin: number
  contribution_margin: number
  break_even_units: number
  break_even_revenue: number
  roi_pct: number
  payback_months: number
  payback_never: boolean
  working_capital_requirement: number
  funding_gap: number
  margin_of_safety_pct: number
  warnings: string[]
  contribution_per_unit: number
}

export default function Financials() {
  const { t } = useTranslation()
  const qc = useQueryClient()
  const [form, setForm] = useState<Record<string, string>>({})
  const [months, setMonths] = useState(6)
  const [openingCash, setOpeningCash] = useState('')
  const [explain, setExplain] = useState<string | null>(null)
  const [explainLoading, setExplainLoading] = useState(false)
  const [explainError, setExplainError] = useState('')
  const [loan, setLoan] = useState<any>(null)
  const [loanLoading, setLoanLoading] = useState(false)
  const [loanError, setLoanError] = useState('')
  const [funding, setFunding] = useState<any>(null)
  const [fundingLoading, setFundingLoading] = useState(false)
  const [fundingError, setFundingError] = useState('')

  const { data: business } = useQuery({
    queryKey: ['my-business'],
    queryFn: async () => (await api.get('/business/me')).data,
  })
  const bizId = business?.exists && business.id > 0 ? business.id : null

  const { data: latest } = useQuery({
    queryKey: ['financials-latest', bizId],
    queryFn: async () => (await api.get(`/business/${bizId}/financials/latest`)).data,
    enabled: !!bizId,
  })

  useEffect(() => {
    if (latest?.input) {
      const f: Record<string, string> = {}
      for (const { key } of FIELDS) f[key] = latest.input[key] ?? ''
      setForm(f)
    }
  }, [latest?.input?.selling_price])

  const analyze = useMutation({
    mutationFn: async () => {
      const payload: Record<string, number> = {}
      for (const { key } of FIELDS) payload[key] = form[key] === '' ? 0 : Number(form[key])
      const { data } = await api.post(`/business/${bizId}/financials/analyze`, payload)
      return data as FinResult
    },
    onSuccess: (data) => {
      setExplain(null)
      qc.invalidateQueries({ queryKey: ['financials-latest'] })
      qc.invalidateQueries({ queryKey: ['health-score'] })
    },
  })

  const scenarios = useMutation({
    mutationFn: async () => (await api.post(`/business/${bizId}/financials/scenarios`, {})).data,
  })

  const cashflow = useMutation({
    mutationFn: async (m: number) =>
      (await api.post(`/business/${bizId}/financials/cashflow`, {
        months: m,
        opening_cash: openingCash === '' ? null : Number(openingCash),
      })).data,
  })

  const runLoan = async () => {
    setLoanLoading(true)
    setLoanError('')
    try {
      const { data } = await api.get(`/business/${bizId}/loan-readiness`)
      setLoan(data)
    } catch (err) {
      setLoan(null)
      setLoanError(friendlyError(err))
    } finally {
      setLoanLoading(false)
    }
  }

  const runFunding = async () => {
    setFundingLoading(true)
    setFundingError('')
    try {
      const { data } = await api.post(`/business/${bizId}/funding-plan`, {})
      setFunding(data)
    } catch (err) {
      setFunding(null)
      setFundingError(friendlyError(err))
    } finally {
      setFundingLoading(false)
    }
  }

  const runExplain = async () => {
    setExplainLoading(true)
    setExplainError('')
    try {
      const { data } = await api.post(`/business/${bizId}/financials/explain`, {
        result: analyze.data,
        language: localStorage.getItem('gum_lang') || 'en',
      })
      setExplain(data.explanation || 'No explanation available right now.')
    } catch (err) {
      setExplainError(friendlyError(err))
    } finally {
      setExplainLoading(false)
    }
  }

  if (!bizId) {
    return <ErrorState message={t('dashboard.no_business')} />
  }

  const r = analyze.data
  const scenarioData = scenarios.data
    ? [
        { name: t('financials.conservative'), profit: scenarios.data.CONSERVATIVE.net_profit, revenue: scenarios.data.CONSERVATIVE.monthly_revenue },
        { name: t('financials.base'), profit: scenarios.data.BASE.net_profit, revenue: scenarios.data.BASE.monthly_revenue },
        { name: t('financials.optimistic'), profit: scenarios.data.OPTIMISTIC.net_profit, revenue: scenarios.data.OPTIMISTIC.monthly_revenue },
      ]
    : []
  const cfRows = cashflow.data?.rows || []

  return (
    <div className="max-w-3xl mx-auto space-y-5">
      <h1 className="text-xl font-bold">{t('financials.title')}</h1>

      {/* Input form */}
      <div className="card">
        <h2 className="font-semibold mb-3">{t('financials.enter_numbers')}</h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          {FIELDS.map(({ key, keyT }) => (
            <div key={key}>
              <label className="label">{t(`financials.${keyT}`)}</label>
              <input className="input" type="number" min={0} inputMode="decimal" value={form[key] ?? ''}
                     onChange={(e) => setForm({ ...form, [key]: e.target.value })} />
            </div>
          ))}
        </div>
        {analyze.isError && (
          <div className="mt-3 rounded-xl bg-red-50 px-3 py-2 text-sm text-red-700">
            {friendlyError(analyze.error)}
          </div>
        )}
        <button className="btn-primary mt-4" disabled={analyze.isPending} onClick={() => analyze.mutate()}>
          {t('financials.analyze')}
        </button>
      </div>

      {/* Results */}
      {r && (
        <>
          <div className="card">
            <div className="flex items-center justify-between mb-3">
              <h2 className="font-semibold">{t('financials.results')}</h2>
              <button className="text-sm font-semibold text-primary-600" onClick={runExplain} disabled={explainLoading}>
                {explainLoading ? '...' : t('financials.explain')}
              </button>
            </div>
            <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
              {[
                [t('financials.monthly_revenue'), inr(r.monthly_revenue)],
                [t('financials.net_profit'), inr(r.net_profit)],
                [t('financials.profit_margin'), `${r.profit_margin}%`],
                [t('financials.contribution_margin'), `${r.contribution_margin}%`],
                [t('financials.break_even_units'), `${Math.round(r.break_even_units)}`],
                [t('financials.break_even_revenue'), inr(r.break_even_revenue)],
                [t('financials.roi'), `${r.roi_pct}%`],
                [t('financials.payback'), r.payback_never ? '—' : `${r.payback_months} ${t('financials.months')}`],
                [t('financials.margin_of_safety'), `${r.margin_of_safety_pct}%`],
                [t('financials.working_capital'), inr(r.working_capital_requirement)],
                [t('financials.funding_gap'), inr(r.funding_gap)],
              ].map(([label, value]) => (
                <div key={String(label)} className="rounded-xl bg-muted/60 px-3 py-2">
                  <div className="text-xs text-muted-foreground">{label}</div>
                  <div className="font-bold text-foreground">{value}</div>
                </div>
              ))}
            </div>
            {r.warnings?.length > 0 && (
              <div className="mt-3 rounded-xl bg-amber-50 px-3 py-2 text-sm text-amber-800">
                {r.warnings.map((w, i) => <div key={i}>⚠️ {w}</div>)}
              </div>
            )}
            {explainError && <div className="mt-2 text-sm text-red-600">{explainError}</div>}
            {explain && (
              <div className="mt-3 rounded-xl bg-primary-50 px-3 py-3 text-sm text-primary-900">
                <div className="font-semibold mb-1">{t('financials.ai_explanation')}</div>
                {explain}
              </div>
            )}
          </div>

          {/* Scenarios */}
          <div className="card">
            <div className="flex items-center justify-between mb-3 flex-wrap gap-2">
              <h2 className="font-semibold">{t('financials.scenarios')}</h2>
              <button className="btn-secondary !py-2 !px-4 text-sm" disabled={scenarios.isPending}
                      onClick={() => scenarios.mutate()}>
                Compare
              </button>
            </div>
            {scenarioData.length > 0 && (
              <div style={{ height: 220 }}>
                <ResponsiveContainer>
                  <BarChart data={scenarioData}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="name" fontSize={12} />
                    <YAxis fontSize={11} tickFormatter={(v) => `${Math.round(v / 1000)}k`} />
                    <Tooltip formatter={(v) => inr(Number(v))} />
                    <Legend />
                    <Bar dataKey="revenue" fill="var(--chart-1)" radius={[6, 6, 0, 0]} name={t('financials.monthly_revenue')} />
                    <Bar dataKey="profit" fill="var(--chart-3)" radius={[6, 6, 0, 0]} name={t('financials.net_profit')} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
            {scenarioData.length > 0 && (
              <div className="mt-3 grid grid-cols-3 gap-2 text-center text-sm">
                {scenarioData.map((s) => (
                  <div key={s.name} className="rounded-xl bg-muted/60 py-2">
                    <div className="text-xs text-muted-foreground">{s.name}</div>
                    <div className={`font-bold ${s.profit >= 0 ? 'text-green-700' : 'text-red-600'}`}>{inr(s.profit)}</div>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Loan readiness + funding plan */}
          <div className="card">
            <div className="flex items-center justify-between mb-3 flex-wrap gap-2">
              <h2 className="font-semibold">{t('dashboard.loan_readiness')}</h2>
              <button className="btn-secondary !py-2 !px-4 text-sm" disabled={loanLoading}
                      onClick={runLoan}>
                {loanLoading ? '...' : t('financials.loan_check')}
              </button>
            </div>
            {loanError && <div className="rounded-xl bg-red-50 px-3 py-2 text-sm text-red-700">{loanError}</div>}
            {loan && (
              <div className="flex flex-col sm:flex-row items-center gap-4">
                <ScoreRing score={loan.score} />
                <div className="flex-1 w-full text-sm">
                  {loan.strong_areas?.length > 0 && (
                    <div className="mb-1 text-green-700">✅ {t('financials.loan_strong')}: {loan.strong_areas.join(', ')}</div>
                  )}
                  {loan.weak_areas?.length > 0 && (
                    <div className="mb-1 text-amber-700">⚠️ {t('financials.loan_weak')}: {loan.weak_areas.join(', ')}</div>
                  )}
                  <ul className="list-disc list-inside text-foreground">
                    {loan.recommendations?.slice(0, 4).map((rec: string, i: number) => <li key={i}>{rec}</li>)}
                  </ul>
                  <div className="mt-2 text-[11px] text-stone-400">{loan.disclaimer}</div>
                </div>
              </div>
            )}
          </div>

          <div className="card">
            <div className="flex items-center justify-between mb-3 flex-wrap gap-2">
              <h2 className="font-semibold">{t('financials.funding_title')}</h2>
              <button className="btn-secondary !py-2 !px-4 text-sm" disabled={fundingLoading}
                      onClick={runFunding}>
                {fundingLoading ? '...' : t('financials.funding_compute')}
              </button>
            </div>
            {fundingError && <div className="rounded-xl bg-red-50 px-3 py-2 text-sm text-red-700">{fundingError}</div>}
            {funding && (
              <>
                <div className="grid grid-cols-2 md:grid-cols-3 gap-3 text-sm">
                  {[
                    [t('financials.funding_promoter'), inr(funding.promoter_contribution)],
                    [t('financials.funding_debt'), inr(funding.debt_requirement)],
                    [t('financials.working_capital'), inr(funding.working_capital)],
                    [t('financials.funding_emergency'), inr(funding.emergency_buffer)],
                    [t('financials.funding_total'), inr(funding.total_requirement)],
                    [t('financials.funding_gap'), inr(funding.funding_gap)],
                  ].map(([label, value]) => (
                    <div key={String(label)} className="rounded-xl bg-muted/60 px-3 py-2">
                      <div className="text-xs text-muted-foreground">{label}</div>
                      <div className="font-bold text-foreground">{value}</div>
                    </div>
                  ))}
                </div>
                <ul className="mt-3 text-xs text-muted-foreground list-disc list-inside">
                  {Object.values(funding.rationale || {}).map((r: any, i: number) => <li key={i}>{String(r)}</li>)}
                </ul>
              </>
            )}
          </div>

          {/* Cash flow */}
          <div className="card">
            <h2 className="font-semibold mb-3">{t('financials.cashflow')}</h2>
            <div className="flex flex-wrap items-end gap-3 mb-4">
              <div className="flex gap-1.5">
                {[3, 6, 12].map((m) => (
                  <button key={m}
                          className={`rounded-lg px-3 py-1.5 text-sm font-medium ${months === m ? 'bg-primary-600 text-white' : 'bg-muted text-foreground'}`}
                          onClick={() => setMonths(m)}>
                    {t(`financials.cash_${m}`)}
                  </button>
                ))}
              </div>
              <div>
                <label className="label">{t('financials.opening_cash')}</label>
                <input className="input !w-40" type="number" min={0} value={openingCash}
                       onChange={(e) => setOpeningCash(e.target.value)} />
              </div>
              <button className="btn-secondary !py-2 !px-4 text-sm" disabled={cashflow.isPending}
                      onClick={() => cashflow.mutate(months)}>
                {t('financials.cashflow')}
              </button>
            </div>

            {cashflow.data?.warning && (
              <div className="mb-3 rounded-xl bg-red-50 px-3 py-2 text-sm text-red-700">
                {t('financials.cash_warning', { months: cashflow.data.negative_months.join(', ') })}
              </div>
            )}

            {cfRows.length > 0 && (
              <div style={{ height: 220 }}>
                <ResponsiveContainer>
                  <LineChart data={cfRows}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="month" fontSize={11} />
                    <YAxis fontSize={11} tickFormatter={(v) => `${Math.round(v / 1000)}k`} />
                    <Tooltip formatter={(v) => inr(Number(v))} />
                    <Legend />
                    <Line type="monotone" dataKey="closing_cash" stroke="var(--chart-1)" strokeWidth={2}
                          name={t('financials.closing')} dot={false} />
                    <Line type="monotone" dataKey="cash_inflow" stroke="var(--chart-4)" strokeWidth={1.5}
                          name={t('financials.inflow')} dot={false} />
                    <Line type="monotone" dataKey="cash_outflow" stroke="var(--chart-5)" strokeWidth={1.5}
                          name={t('financials.outflow')} dot={false} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            )}
            {cfRows.length > 0 && (
              <div className="mt-3 overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="text-left text-xs text-muted-foreground border-b">
                      <th className="py-1.5">{t('financials.month')}</th>
                      <th>{t('financials.opening')}</th>
                      <th>{t('financials.inflow')}</th>
                      <th>{t('financials.outflow')}</th>
                      <th>{t('financials.closing')}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {cfRows.map((row: { month: number; opening_cash: number; cash_inflow: number; cash_outflow: number; closing_cash: number; negative: boolean }) => (
                      <tr key={row.month} className={`border-b border-border ${row.negative ? 'bg-red-50' : ''}`}>
                        <td className="py-1.5">{row.month}</td>
                        <td>{inr(row.opening_cash)}</td>
                        <td>{inr(row.cash_inflow)}</td>
                        <td>{inr(row.cash_outflow)}</td>
                        <td className={row.negative ? 'text-red-600 font-bold' : ''}>{inr(row.closing_cash)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </>
      )}
    </div>
  )
}
