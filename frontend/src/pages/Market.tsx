import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { api, friendlyError } from '../api/client'
import { LoadingCard } from '../components/Spinner'
import { ErrorState, EmptyState } from '../components/ErrorState'
import { ScoreRing } from '../components/ScoreRing'
import { inr } from '../utils/format'

export default function Market() {
  const { t } = useTranslation()
  const qc = useQueryClient()
  const [showForm, setShowForm] = useState(false)
  const [comp, setComp] = useState({ name: '', product: '', price: '', location: '', strength: '', weakness: '', differentiator: '' })

  const { data: business } = useQuery({
    queryKey: ['my-business'],
    queryFn: async () => (await api.get('/business/me')).data,
  })
  const bizId = business?.exists && business.id > 0 ? business.id : null

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['market', bizId],
    queryFn: async () => (await api.get(`/business/${bizId}/market`)).data,
    enabled: !!bizId,
  })

  const { data: comps } = useQuery({
    queryKey: ['competitors', bizId],
    queryFn: async () => (await api.get(`/business/${bizId}/competitors`)).data,
    enabled: !!bizId,
  })

  const addComp = useMutation({
    mutationFn: async () => {
      await api.post(`/business/${bizId}/competitors`, {
        ...comp,
        price: comp.price === '' ? null : Number(comp.price),
      })
    },
    onSuccess: () => {
      setComp({ name: '', product: '', price: '', location: '', strength: '', weakness: '', differentiator: '' })
      setShowForm(false)
      qc.invalidateQueries({ queryKey: ['competitors'] })
    },
  })

  const delComp = useMutation({
    mutationFn: async (id: number) => api.delete(`/business/${bizId}/competitors/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['competitors'] }),
  })

  if (!bizId) return <ErrorState message={t('dashboard.no_business')} />
  if (isLoading) return <LoadingCard />
  if (error) return <ErrorState message={friendlyError(error)} onRetry={refetch} />

  const swot = data?.swot || { strengths: [], weaknesses: [], opportunities: [], threats: [] }

  return (
    <div className="max-w-3xl mx-auto space-y-5">
      <h1 className="text-xl font-bold">{t('market.title')}</h1>

      {/* Data labels explainer */}
      <div className="card bg-muted/60">
        <h2 className="font-semibold text-sm mb-2">{t('market.data_labels')}</h2>
        <ul className="text-xs text-foreground space-y-1">
          <li>🟢 {t('market.real_data')}</li>
          <li>🟡 {t('market.estimated')}</li>
          <li>🔵 {t('market.ai_inference')}</li>
          <li>⚪ {t('market.no_data')}</li>
        </ul>
      </div>

      {/* Opportunity score */}
      {data?.opportunity && (
        <div className="card">
          <h2 className="font-semibold mb-2">{t('market.opportunity_score')}</h2>
          <div className="flex flex-col sm:flex-row items-center gap-4">
            <ScoreRing score={data.opportunity.score} />
            <div className="flex-1 w-full space-y-1.5">
              {data.opportunity.components.map((c: { component: string; earned: number; max: number; explanation: string }) => (
                <div key={c.component}>
                  <div className="flex justify-between text-xs">
                    <span className="font-medium">{c.component}</span>
                    <span className="text-muted-foreground">{c.earned}/{c.max}</span>
                  </div>
                  <div className="h-1.5 rounded-full bg-muted">
                    <div className="h-1.5 rounded-full bg-primary-500" style={{ width: `${(c.earned / c.max) * 100}%` }} />
                  </div>
                  <div className="text-[11px] text-stone-400">{c.explanation}</div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* SWOT */}
      <div className="card">
        <h2 className="font-semibold mb-3">{t('market.swot')}</h2>
        <div className="grid md:grid-cols-2 gap-3">
          {[
            [t('market.strengths'), swot.strengths, 'bg-green-50'],
            [t('market.weaknesses'), swot.weaknesses, 'bg-red-50'],
            [t('market.opportunities'), swot.opportunities, 'bg-blue-50'],
            [t('market.threats'), swot.threats, 'bg-amber-50'],
          ].map(([title, items, bg]) => (
            <div key={String(title)} className={`rounded-xl ${bg} p-3`}>
              <div className="font-semibold text-sm mb-1">{String(title)}</div>
              <ul className="text-sm text-foreground list-disc list-inside">
                {(items as string[]).map((i, idx) => <li key={idx}>{i}</li>)}
              </ul>
            </div>
          ))}
        </div>
      </div>

      {/* Competitors */}
      <div className="card">
        <div className="flex items-center justify-between mb-3">
          <h2 className="font-semibold">{t('market.competitors')}</h2>
          <button className="btn-secondary !py-2 !px-4 text-sm" onClick={() => setShowForm(!showForm)}>
            {t('market.add_competitor')}
          </button>
        </div>

        {showForm && (
          <div className="mb-4 grid grid-cols-1 sm:grid-cols-2 gap-3 rounded-xl bg-muted/60 p-3">
            {([
              ['name', 'comp_name'], ['product', 'comp_product'], ['price', 'comp_price'],
              ['location', 'comp_location'], ['strength', 'comp_strength'],
              ['weakness', 'comp_weakness'], ['differentiator', 'comp_diff'],
            ] as const).map(([key, keyT]) => (
              <div key={key}>
                <label className="label">{t(`market.${keyT}`)}</label>
                <input className="input" value={(comp as Record<string, string>)[key]}
                       onChange={(e) => setComp({ ...comp, [key]: e.target.value })} />
              </div>
            ))}
            {addComp.isError && <div className="text-sm text-red-600 sm:col-span-2">{friendlyError(addComp.error)}</div>}
            <div className="sm:col-span-2">
              <button className="btn-primary" disabled={addComp.isPending || !comp.name}
                      onClick={() => addComp.mutate()}>
                {t('market.save')}
              </button>
            </div>
          </div>
        )}

        {(!comps || comps.length === 0) ? (
          <EmptyState icon="🏪" message={t('market.no_competitors')} />
        ) : (
          <div className="space-y-2">
            {comps.map((c: { id: number; name: string; product?: string; price?: number; location?: string; strength?: string; weakness?: string; differentiator?: string }) => (
              <div key={c.id} className="rounded-xl border border-border p-3">
                <div className="flex justify-between items-start">
                  <div>
                    <div className="font-semibold text-sm">{c.name}</div>
                    <div className="text-xs text-muted-foreground">
                      {c.product} {c.price ? `• ${inr(c.price)}` : ''} {c.location ? `• ${c.location}` : ''}
                    </div>
                  </div>
                  <button className="text-xs text-red-500" onClick={() => delComp.mutate(c.id)}>
                    {t('market.delete')}
                  </button>
                </div>
                <div className="mt-1.5 grid grid-cols-1 sm:grid-cols-3 gap-1 text-xs text-foreground">
                  {c.strength && <div>💪 {c.strength}</div>}
                  {c.weakness && <div>⚠️ {c.weakness}</div>}
                  {c.differentiator && <div>✨ {c.differentiator}</div>}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Honesty note */}
      {data?.context?.honesty_note && (
        <div className="card bg-blue-50 text-sm text-blue-800">{data.context.honesty_note}</div>
      )}
    </div>
  )
}
