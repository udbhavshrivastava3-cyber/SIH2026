import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { Crosshair, Plus, ThumbsUp, ThumbsDown, Lightbulb, ShieldAlert } from 'lucide-react'
import { api, friendlyError } from '../api/client'
import { LoadingCard } from '../components/Spinner'
import { ErrorState, EmptyState } from '../components/ErrorState'
import { ScoreRing } from '../components/ScoreRing'
import MapPicker, { type MapMarker } from '../components/MapPicker'
import { inr } from '../utils/format'
import { useBusiness } from '../context/BusinessContext'

const SWOT_META = {
  strengths: { icon: ThumbsUp, cls: 'border-l-success bg-success/5 text-success' },
  weaknesses: { icon: ThumbsDown, cls: 'border-l-destructive bg-destructive/5 text-destructive' },
  opportunities: { icon: Lightbulb, cls: 'border-l-saffron-500 bg-saffron-500/5 text-saffron-600 dark:text-saffron-400' },
  threats: { icon: ShieldAlert, cls: 'border-l-saffron-500 bg-saffron-500/5 text-saffron-600 dark:text-saffron-400' },
} as const

export default function Market() {
  const { t } = useTranslation()
  const qc = useQueryClient()
  const { business, bizId } = useBusiness()
  const [showForm, setShowForm] = useState(false)
  const [savingPin, setSavingPin] = useState(false)
  const [pinSaved, setPinSaved] = useState(false)
  const [pinError, setPinError] = useState('')
  const [locatingId, setLocatingId] = useState<number | null>(null)
  const [comp, setComp] = useState({ name: '', product: '', price: '', location: '', strength: '', weakness: '', differentiator: '' })

  const fullBiz = useQuery({
    queryKey: ['business-detail', bizId],
    queryFn: async () => (await api.get(`/business/${bizId}`)).data,
    enabled: bizId > 0,
  })

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['market', bizId],
    queryFn: async () => (await api.get(`/business/${bizId}/market`)).data,
    enabled: bizId > 0,
  })

  const { data: comps } = useQuery({
    queryKey: ['competitors', bizId],
    queryFn: async () => (await api.get(`/business/${bizId}/competitors`)).data,
    enabled: bizId > 0,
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

  const setCompCoords = useMutation({
    mutationFn: async ({ id, lat, lon }: { id: number; lat: number; lon: number }) => {
      const current = (comps || []).find((c: { id: number }) => c.id === id)
      await api.put(`/business/${bizId}/competitors/${id}`, {
        name: current?.name ?? '',
        product: current?.product ?? null,
        price: current?.price ?? null,
        location: current?.location ?? null,
        strength: current?.strength ?? null,
        weakness: current?.weakness ?? null,
        differentiator: current?.differentiator ?? null,
        latitude: lat,
        longitude: lon,
      })
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: ['competitors'] }),
  })

  const saveBizPin = useMutation({
    mutationFn: async ({ lat, lon }: { lat: number; lon: number }) =>
      (await api.put(`/geo/business/${bizId}/location`, { latitude: lat, longitude: lon })).data,
    onSuccess: () => {
      setPinSaved(true)
      setPinError('')
      qc.invalidateQueries({ queryKey: ['business-detail'] })
      setTimeout(() => setPinSaved(false), 2500)
    },
    onError: (e) => setPinError(friendlyError(e)),
  })

  const onMapPick = (lat: number, lon: number) => {
    setPinError('')
    saveBizPin.mutate({ lat, lon })
  }

  const locateComp = async (c: { id: number; name: string; location?: string }) => {
    const q = (c.location || '').trim()
    if (q.length < 2) return
    setLocatingId(c.id)
    setPinError('')
    try {
      const res = await api.get('/geo/search', { params: { q: q.includes(',') ? q : `${q}, ${fullBiz.data?.state || ''}`, limit: 1 } })
      const hit = res.data?.results?.[0]
      if (hit) {
        setCompCoords.mutate({ id: c.id, lat: hit.lat, lon: hit.lon })
      } else {
        setPinError(t('market.map_no_results'))
      }
    } catch (e) {
      setPinError(friendlyError(e))
    } finally {
      setLocatingId(null)
    }
  }

  if (bizId === 0) return <ErrorState message={t('dashboard.no_business')} />
  if (isLoading) return <LoadingCard />
  if (error) return <ErrorState message={friendlyError(error)} onRetry={refetch} />

  const swot = data?.swot || { strengths: [], weaknesses: [], opportunities: [], threats: [] }

  // Business pin (persisted coordinates) + competitor pins with resolved coordinates.
  const bizLat = fullBiz.data?.latitude ?? null
  const bizLon = fullBiz.data?.longitude ?? null
  const markers: MapMarker[] = (comps || [])
    .filter((c: { latitude?: number | null; longitude?: number | null }) =>
      c.latitude != null && c.longitude != null)
    .map((c: { id: number; name: string; latitude: number; longitude: number }) => ({
      lat: c.latitude, lon: c.longitude, label: `${c.name} — ${t('market.competitor_pin')}`, kind: 'competitor' as const,
    }))

  return (
    <div className="space-y-5">
      <h1>{t('market.title')}</h1>

      {/* Opportunity score */}
      {data?.opportunity && (
        <div className="card">
          <h2 className="text-base font-semibold">{t('market.opportunity_score')}</h2>
          <div className="mt-2 flex flex-col items-center gap-5 sm:flex-row">
            <ScoreRing score={data.opportunity.score} size={110} />
            <div className="flex-1 space-y-2">
              {data.opportunity.components.map((c: { component: string; earned: number; max: number; explanation: string }) => (
                <div key={c.component}>
                  <div className="flex justify-between text-sm">
                    <span className="font-medium">{c.component}</span>
                    <span className="text-muted-foreground">{c.earned}/{c.max}</span>
                  </div>
                  <div className="mt-0.5 h-1.5 rounded-full bg-muted">
                    <div className="h-1.5 rounded-full bg-primary" style={{ width: `${(c.earned / c.max) * 100}%` }} />
                  </div>
                  <div className="mt-0.5 text-xs text-muted-foreground">{c.explanation}</div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* SWOT — semantic tokens, readable in both themes */}
      <section>
        <h2 className="mb-3 text-lg font-semibold">{t('market.swot')}</h2>
        <div className="grid gap-3 md:grid-cols-2">
          {(Object.keys(SWOT_META) as (keyof typeof SWOT_META)[]).map((key) => {
            const meta = SWOT_META[key]
            const items = swot[key] as string[]
            const Icon = meta.icon
            return (
              <div key={key} className={`rounded-lg border border-l-4 bg-card p-4 ${meta.cls}`}>
                <div className="mb-2 flex items-center gap-2 text-sm font-bold uppercase tracking-wide">
                  <Icon size={16} />
                  {t(`market.${key}`)}
                </div>
                {(!items || items.length === 0) ? (
                  <p className="text-sm text-muted-foreground">{t('common.no_data')}</p>
                ) : (
                  <ul className="space-y-1.5">
                    {items.map((i, idx) => (
                      <li key={idx} className="flex items-start gap-2 text-sm text-foreground">
                        <span aria-hidden className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-current opacity-60" />
                        {i}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            )
          })}
        </div>
      </section>

      {/* Map */}
      <div className="card">
        <div className="flex items-center justify-between gap-2">
          <h2 className="text-base font-semibold">{t('market.map_title')}</h2>
          {(bizLat != null && bizLon != null) && (
            <span className="chip bg-primary/10 text-primary">📍 {t('market.map_location_saved')}</span>
          )}
        </div>
        {pinSaved && <p className="mt-2 text-xs font-medium text-success">✓ {t('market.map_picked')}</p>}
        {pinError && <p className="mt-2 text-xs text-destructive">{pinError}</p>}
        <div className="mt-3">
          <MapPicker
            height={340}
            lat={bizLat}
            lon={bizLon}
            onPick={onMapPick}
            markers={markers}
          />
        </div>
        <p className="mt-2 text-xs text-muted-foreground">{t('market.map_click_to_save')}</p>
        {markers.length > 0 && (
          <p className="mt-1 text-xs text-muted-foreground">
            📍 {markers.length} {t('market.competitors').toLowerCase()} — {t('market.competitors_shown_note')}
          </p>
        )}
      </div>

      {/* Competitors */}
      <div className="card">
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-base font-semibold">{t('market.competitors')}</h2>
          <button className="btn-secondary !py-2 text-sm" onClick={() => setShowForm(!showForm)}>
            <Plus size={15} /> {t('market.add_competitor')}
          </button>
        </div>

        {showForm && (
          <div className="mb-4 grid grid-cols-1 gap-3 rounded-lg border bg-muted/40 p-3 sm:grid-cols-2">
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
            {addComp.isError && <div className="text-sm text-destructive sm:col-span-2">{friendlyError(addComp.error)}</div>}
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
          <div className="grid gap-2.5 md:grid-cols-2">
            {comps.map((c: { id: number; name: string; product?: string; price?: number; location?: string; latitude?: number | null; longitude?: number | null; strength?: string; weakness?: string; differentiator?: string }) => (
              <div key={c.id} className="rounded-lg border p-3.5">
                <div className="flex justify-between items-start gap-2">
                  <div>
                    <div className="font-semibold">{c.name}</div>
                    <div className="text-xs text-muted-foreground">
                      {c.product} {c.price ? `• ${inr(c.price)}` : ''} {c.location ? `• ${c.location}` : ''}
                    </div>
                  </div>
                  <button className="text-xs font-medium text-destructive hover:underline" onClick={() => delComp.mutate(c.id)}>
                    {t('market.delete')}
                  </button>
                </div>
                <div className="mt-2 grid gap-1 text-xs sm:grid-cols-3">
                  {c.strength && <div className="text-success">💪 {c.strength}</div>}
                  {c.weakness && <div className="text-destructive">⚠️ {c.weakness}</div>}
                  {c.differentiator && <div className="text-primary">✨ {c.differentiator}</div>}
                </div>
                <div className="mt-2 flex items-center justify-between gap-2 border-t pt-2">
                  {c.latitude != null && c.longitude != null ? (
                    <span className="text-xs font-medium text-primary">📍 {t('market.on_map')}</span>
                  ) : (
                    <span className="text-xs text-muted-foreground">{t('market.not_on_map')}</span>
                  )}
                  {c.location && c.latitude == null && (
                    <button
                      className="inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline"
                      disabled={locatingId === c.id}
                      onClick={() => locateComp(c)}
                    >
                      <Crosshair size={12} className={locatingId === c.id ? 'animate-spin' : ''} />
                      {t('market.locate')}
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Data labels explainer */}
      <div className="card bg-muted/50">
        <h2 className="text-sm font-semibold">{t('market.data_labels')}</h2>
        <ul className="mt-1.5 space-y-1 text-sm text-foreground">
          <li>🟢 {t('market.real_data')}</li>
          <li>🟡 {t('market.estimated')}</li>
          <li>🔵 {t('market.ai_inference')}</li>
          <li>⚪ {t('market.no_data')}</li>
        </ul>
      </div>

      {/* Honesty note */}
      {data?.context?.honesty_note && (
        <div className="card text-sm text-muted-foreground">{data.context.honesty_note}</div>
      )}
    </div>
  )
}
