import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { Crosshair, GitCompare, MapPin, Pencil, Plus, Trash2 } from 'lucide-react'
import { api, friendlyError } from '../api/client'
import { LoadingCard } from '../components/Spinner'
import { EmptyState, ErrorState } from '../components/ErrorState'
import { ScoreRing } from '../components/ScoreRing'
import MapPicker, { type MapMarker } from '../components/MapPicker'
import { useBusiness } from '../context/BusinessContext'
import { inr } from '../utils/format'

interface Factor {
  component: string
  earned: number
  max: number
  status: string
  explanation: string
}

interface Analysis {
  location_id: number
  label: string
  score: number
  breakdown: Factor[]
  why: string[]
  material_cost: { total_monthly_cost: number | null; items: { material_name: string; unit: string; price: number | null; monthly_cost: number | null; source_type: string }[]; has_data: boolean }
  has_material_data: boolean
  scored_components: number
  total_components: number
}

interface LocationRow {
  id: number
  label: string
  notes?: string | null
  latitude?: number | null
  longitude?: number | null
  population?: number | null
  demand_level?: string | null
  demand_note?: string | null
  competition_count?: number | null
  rent?: number | null
  transport_cost?: number | null
  supplier_access?: string | null
  accessibility?: string | null
}

interface LocationsData {
  locations: LocationRow[]
  analyses: Analysis[]
}

interface CompareRow {
  factor: string
  values: (string | number | null)[]
}

const LEVELS = ['', 'LOW', 'MEDIUM', 'HIGH'] as const
const EMPTY_FORM = {
  label: '', notes: '', latitude: '', longitude: '', population: '',
  demand_level: '', competition_count: '', rent: '', transport_cost: '',
  supplier_access: '', accessibility: '',
}

export default function Locations() {
  const { t } = useTranslation()
  const qc = useQueryClient()
  const { bizId } = useBusiness()
  const [selectedId, setSelectedId] = useState<number | null>(null)
  const [showForm, setShowForm] = useState(false)
  const [editingId, setEditingId] = useState<number | null>(null)
  const [form, setForm] = useState({ ...EMPTY_FORM })
  const [compareIds, setCompareIds] = useState<number[]>([])
  const [showCompare, setShowCompare] = useState(false)
  const [priceForm, setPriceForm] = useState<{ name: string; unit: string; value: string; isNew: boolean } | null>(null)
  const [placeQuery, setPlaceQuery] = useState('')
  const [placeResults, setPlaceResults] = useState<{ label: string; lat: number; lon: number }[]>([])
  const [placeSearching, setPlaceSearching] = useState(false)

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['locations', bizId],
    queryFn: async () => (await api.get(`/business/${bizId}/locations`)).data as LocationsData,
    enabled: bizId > 0,
  })

  const locations = data?.locations ?? []
  const analyses = data?.analyses ?? []
  const selected = locations.find((l) => l.id === selectedId) ?? null
  const selectedAnalysis = analyses.find((a) => a.location_id === selectedId) ?? null

  // Per-location material prices for the details panel
  const { data: locPrices } = useQuery({
    queryKey: ['location-prices', bizId, selectedId],
    queryFn: async () => (await api.get(`/business/${bizId}/locations/${selectedId}/raw-material-prices`)).data,
    enabled: bizId > 0 && selectedId != null,
  })

  const { data: compareData } = useQuery({
    queryKey: ['location-compare', bizId, compareIds],
    queryFn: async () => (await api.post(`/business/${bizId}/locations/compare`, { location_ids: compareIds })).data,
    enabled: bizId > 0 && compareIds.length >= 2 && showCompare,
  })

  const invalidate = () => {
    qc.invalidateQueries({ queryKey: ['locations'] })
    qc.invalidateQueries({ queryKey: ['location-prices'] })
    qc.invalidateQueries({ queryKey: ['location-compare'] })
    qc.invalidateQueries({ queryKey: ['risks'] })
  }

  const save = useMutation({
    mutationFn: async () => {
      const num = (v: string) => (v === '' ? null : Number(v))
      const payload = {
        label: form.label.trim(),
        notes: form.notes || null,
        latitude: num(form.latitude),
        longitude: num(form.longitude),
        population: num(form.population),
        demand_level: form.demand_level || null,
        competition_count: num(form.competition_count),
        rent: num(form.rent),
        transport_cost: num(form.transport_cost),
        supplier_access: form.supplier_access || null,
        accessibility: form.accessibility || null,
      }
      if (editingId) await api.put(`/business/${bizId}/locations/${editingId}`, payload)
      else await api.post(`/business/${bizId}/locations`, payload)
    },
    onSuccess: () => {
      setShowForm(false)
      setEditingId(null)
      setForm({ ...EMPTY_FORM })
      invalidate()
    },
  })

  const del = useMutation({
    mutationFn: async (id: number) => api.delete(`/business/${bizId}/locations/${id}`),
    onSuccess: () => { setSelectedId(null); invalidate() },
  })

  const savePrice = useMutation({
    mutationFn: async () => {
      if (!selectedId || !priceForm) return
      await api.post(`/business/${bizId}/locations/${selectedId}/raw-material-prices`, {
        material_name: priceForm.name.trim(),
        unit: priceForm.unit.trim() || 'kg',
        price: priceForm.value === '' ? null : Number(priceForm.value),
        source_type: 'USER_ENTERED',
      })
    },
    onSuccess: () => { setPriceForm(null); invalidate() },
  })

  // Pre-fill every location's price list from the business's tracked materials
  // (price = null = 'price unavailable' until the user enters values).
  const seedPrices = useMutation({
    mutationFn: async () => api.post(`/business/${bizId}/locations/seed-from-materials`),
    onSuccess: invalidate,
  })

  const markers: MapMarker[] = useMemo(
    () => locations
      .filter((l) => l.latitude != null && l.longitude != null)
      .map((l) => ({
        lat: l.latitude!, lon: l.longitude!,
        label: `${l.label}${selectedId === l.id ? ' ★' : ''}`,
        kind: selectedId === l.id ? ('picked' as const) : ('primary' as const),
      })),
    [locations, selectedId],
  )

  if (bizId === 0) return <ErrorState message={t('dashboard.no_business')} />
  if (isLoading) return <LoadingCard />
  if (error) return <ErrorState message={friendlyError(error)} onRetry={refetch} />

  const openEdit = (l: LocationRow) => {
    setEditingId(l.id)
    setForm({
      label: l.label, notes: l.notes || '',
      latitude: l.latitude != null ? String(l.latitude) : '',
      longitude: l.longitude != null ? String(l.longitude) : '',
      population: l.population != null ? String(l.population) : '',
      demand_level: l.demand_level || '',
      competition_count: l.competition_count != null ? String(l.competition_count) : '',
      rent: l.rent != null ? String(l.rent) : '',
      transport_cost: l.transport_cost != null ? String(l.transport_cost) : '',
      supplier_access: l.supplier_access || '',
      accessibility: l.accessibility || '',
    })
    setShowForm(true)
  }

  const toggleCompare = (id: number) => {
    setCompareIds((prev) => prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id].slice(0, 4))
  }

  /** Place search via the app's existing Nominatim proxy — fills lat/lon on the form. */
  const searchPlace = async () => {
    const q = placeQuery.trim()
    if (q.length < 2) return
    setPlaceSearching(true)
    try {
      const res = await api.get('/geo/search', { params: { q, limit: 5 } })
      setPlaceResults(res.data?.results ?? [])
    } catch {
      setPlaceResults([])
    } finally {
      setPlaceSearching(false)
    }
  }

  const choosePlace = (r: { label: string; lat: number; lon: number }) => {
    setPlaceResults([])
    setPlaceQuery('')
    setForm((f) => ({
      ...f,
      latitude: String(r.lat), longitude: String(r.lon),
      label: f.label || r.label.split(',')[0],
    }))
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1>{t('locations.title')}</h1>
          <p className="mt-0.5 text-base text-muted-foreground">{t('locations.subtitle')}</p>
        </div>
        <button className="btn-primary" onClick={() => { setShowForm(!showForm); setEditingId(null); setForm({ ...EMPTY_FORM }) }}>
          <Plus size={16} /> {t('locations.add_location')}
        </button>
      </div>

      {/* Add/edit form */}
      {showForm && (
        <div className="card">
          <h2 className="text-base font-semibold">{editingId ? t('locations.edit_location') : t('locations.add_location')}</h2>
          <p className="mt-1 text-xs text-muted-foreground">{t('locations.form_note')}</p>
          <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            <div className="sm:col-span-2 lg:col-span-3">
              <label className="label">{t('locations.label')} *</label>
              <input className="input" placeholder={t('locations.label_ph')} value={form.label}
                     onChange={(e) => setForm({ ...form, label: e.target.value })} />
            </div>
            <div className="sm:col-span-2 lg:col-span-3">
              <label className="label">{t('locations.search_place')}</label>
              <div className="flex gap-2">
                <input className="input" placeholder={t('locations.search_ph')} value={placeQuery}
                       onChange={(e) => setPlaceQuery(e.target.value)}
                       onKeyDown={(e) => e.key === 'Enter' && (e.preventDefault(), searchPlace())} />
                <button className="btn-secondary !py-2" onClick={searchPlace} disabled={placeSearching} aria-label={t('locations.search_place')}>
                  <Crosshair size={15} className={placeSearching ? 'animate-spin' : ''} />
                </button>
              </div>
              {placeResults.length > 0 && (
                <ul className="mt-1 max-h-40 overflow-auto rounded-lg border bg-card py-1">
                  {placeResults.map((r, i) => (
                    <li key={i}>
                      <button type="button" className="w-full px-3 py-1.5 text-left text-sm hover:bg-muted"
                              onClick={() => choosePlace(r)}>
                        {r.label}
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </div>
            <div>
              <label className="label">{t('locations.latitude')}</label>
              <input className="input" type="number" step="any" value={form.latitude} onChange={(e) => setForm({ ...form, latitude: e.target.value })} />
            </div>
            <div>
              <label className="label">{t('locations.longitude')}</label>
              <input className="input" type="number" step="any" value={form.longitude} onChange={(e) => setForm({ ...form, longitude: e.target.value })} />
            </div>
            <div>
              <label className="label">{t('locations.population')}</label>
              <input className="input" type="number" min={0} placeholder={t('locations.if_known')} value={form.population}
                     onChange={(e) => setForm({ ...form, population: e.target.value })} />
            </div>
            <div>
              <label className="label">{t('locations.demand_level')}</label>
              <select className="input" value={form.demand_level} onChange={(e) => setForm({ ...form, demand_level: e.target.value })}>
                {LEVELS.map((l) => <option key={l} value={l}>{l || t('locations.not_assessed')}</option>)}
              </select>
            </div>
            <div>
              <label className="label">{t('locations.competition')}</label>
              <input className="input" type="number" min={0} placeholder={t('locations.if_known')} value={form.competition_count}
                     onChange={(e) => setForm({ ...form, competition_count: e.target.value })} />
            </div>
            <div>
              <label className="label">{t('locations.rent')}</label>
              <input className="input" type="number" min={0} value={form.rent} onChange={(e) => setForm({ ...form, rent: e.target.value })} />
            </div>
            <div>
              <label className="label">{t('locations.transport')}</label>
              <input className="input" type="number" min={0} value={form.transport_cost} onChange={(e) => setForm({ ...form, transport_cost: e.target.value })} />
            </div>
            <div>
              <label className="label">{t('locations.supplier_access')}</label>
              <select className="input" value={form.supplier_access} onChange={(e) => setForm({ ...form, supplier_access: e.target.value })}>
                {LEVELS.map((l) => <option key={l} value={l}>{l || t('locations.not_assessed')}</option>)}
              </select>
            </div>
            <div>
              <label className="label">{t('locations.accessibility')}</label>
              <select className="input" value={form.accessibility} onChange={(e) => setForm({ ...form, accessibility: e.target.value })}>
                {LEVELS.map((l) => <option key={l} value={l}>{l || t('locations.not_assessed')}</option>)}
              </select>
            </div>
            <div className="sm:col-span-2 lg:col-span-3">
              <label className="label">{t('locations.notes')}</label>
              <textarea className="input" rows={2} value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} />
            </div>
          </div>
          {save.isError && <div className="mt-2 text-sm text-destructive">{friendlyError(save.error)}</div>}
          <div className="mt-4 flex gap-2">
            <button className="btn-primary" disabled={save.isPending || !form.label.trim()} onClick={() => save.mutate()}>{t('common.save')}</button>
            <button className="btn-secondary" onClick={() => { setShowForm(false); setEditingId(null) }}>{t('common.cancel')}</button>
          </div>
        </div>
      )}

      {locations.length === 0 && !showForm ? (
        <EmptyState icon="📍" message={t('locations.no_locations')} />
      ) : locations.length > 0 && (
        <>
          {/* Map + details layout: map first on mobile, side-by-side on desktop (FEATURE 14/15) */}
          <div className="grid gap-4 lg:grid-cols-2">
            <div className="card order-1">
              <h2 className="mb-2 flex items-center gap-2 text-base font-semibold"><MapPin size={16} /> {t('locations.map_title')}</h2>
              <MapPicker
                height={360}
                markers={markers}
                showLocateMe={false}
                onMarkerClick={(id) => setSelectedId(Number(id))}
              />
              <div className="mt-2 space-y-1">
                {locations.map((l) => (
                  <button key={l.id}
                          className={`flex w-full items-center justify-between rounded-lg border px-3 py-2 text-left text-sm transition-colors ${selectedId === l.id ? 'border-primary bg-primary/5' : 'hover:bg-muted/50'}`}
                          onClick={() => setSelectedId(l.id)}>
                    <span className="font-medium">{l.label}</span>
                    <span className="flex items-center gap-2">
                      <span className="chip bg-muted text-muted-foreground">
                        {t('locations.score')}: {analyses.find((a) => a.location_id === l.id)?.score ?? '—'}
                      </span>
                      <input type="checkbox" checked={compareIds.includes(l.id)} onClick={(e) => e.stopPropagation()}
                             onChange={() => toggleCompare(l.id)} title={t('locations.compare_select')} />
                    </span>
                  </button>
                ))}
              </div>
              {compareIds.length >= 2 && (
                <button className="btn-secondary mt-2 w-full" onClick={() => setShowCompare(true)}>
                  <GitCompare size={15} /> {t('locations.compare_btn', { count: compareIds.length })}
                </button>
              )}
            </div>

            {/* Details panel */}
            <div className="card order-2">
              {!selected || !selectedAnalysis ? (
                <div className="flex h-full min-h-40 items-center justify-center text-sm text-muted-foreground">
                  {t('locations.select_hint')}
                </div>
              ) : (
                <div className="space-y-3">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <h2 className="text-base font-semibold">{selected.label}</h2>
                      {selected.notes && <p className="text-xs text-muted-foreground">{selected.notes}</p>}
                    </div>
                    <div className="flex gap-1">
                      <button className="rounded-md p-1.5 text-muted-foreground hover:bg-muted" onClick={() => openEdit(selected)} aria-label={t('common.edit')}>
                        <Pencil size={14} />
                      </button>
                      <button className="rounded-md p-1.5 text-muted-foreground hover:bg-destructive/10 hover:text-destructive" onClick={() => del.mutate(selected.id)} aria-label={t('common.delete')}>
                        <Trash2 size={14} />
                      </button>
                    </div>
                  </div>

                  <div className="flex items-center gap-4">
                    <ScoreRing score={selectedAnalysis.score} size={90} />
                    <div className="flex-1 text-sm">
                      <div className="font-semibold">{t('locations.opportunity')}</div>
                      <div className="text-xs text-muted-foreground">
                        {t('locations.scored_of', { scored: selectedAnalysis.scored_components, total: selectedAnalysis.total_components })}
                      </div>
                    </div>
                  </div>

                  {/* Factor breakdown — WHY (FEATURE 2) */}
                  <div className="space-y-2">
                    {selectedAnalysis.breakdown.map((f) => (
                      <div key={f.component}>
                        <div className="flex justify-between text-sm">
                          <span className={`font-medium ${f.status !== 'SCORED' ? 'text-muted-foreground italic' : ''}`}>
                            {f.component}{f.status !== 'SCORED' ? ` — ${t('locations.data_unavailable')}` : ''}
                          </span>
                          <span className="text-muted-foreground">{f.earned}/{f.max}</span>
                        </div>
                        <div className="mt-0.5 h-1.5 rounded-full bg-muted">
                          <div className="h-1.5 rounded-full bg-primary" style={{ width: `${(f.earned / f.max) * 100}%` }} />
                        </div>
                        <div className="mt-0.5 text-xs text-muted-foreground">{f.explanation}</div>
                      </div>
                    ))}
                  </div>

                  {/* WHY summary */}
                  <div className="rounded-lg bg-primary/5 p-3 text-sm">
                    <div className="mb-1 font-semibold">{t('locations.why_title')}</div>
                    {selectedAnalysis.why.map((w, i) => <div key={i} className="text-foreground">• {w}</div>)}
                  </div>

                  {/* Per-location material prices (FEATURE 3) */}
                  <div>
                    <div className="mb-1 text-sm font-semibold">{t('locations.material_prices')}</div>
                    {(!locPrices?.prices || locPrices.prices.length === 0) ? (
                      <div className="space-y-2">
                        <p className="text-sm text-muted-foreground">{t('locations.no_price_data')}</p>
                        <div className="flex flex-wrap gap-2">
                          <button className="btn-secondary !py-1.5 text-xs" disabled={seedPrices.isPending}
                                  onClick={() => seedPrices.mutate()}>
                            {t('locations.seed_prices')}
                          </button>
                          <button className="btn-secondary !py-1.5 text-xs"
                                  onClick={() => setPriceForm({ name: '', unit: 'kg', value: '', isNew: true })}>
                            <Plus size={13} /> {t('locations.add_price')}
                          </button>
                        </div>
                        {seedPrices.isError && <div className="text-xs text-destructive">{friendlyError(seedPrices.error)}</div>}
                      </div>
                    ) : (
                      <div className="grid grid-cols-2 gap-1.5 text-sm sm:grid-cols-3">
                        {locPrices.prices.map((p: { id: number; material_name: string; unit: string; price: number | null; source_type: string }) => (
                          <button key={p.id}
                                  className="flex items-center justify-between rounded-lg border px-2.5 py-1.5 text-left hover:bg-muted/50"
                                  onClick={() => setPriceForm({ name: p.material_name, unit: p.unit, value: p.price != null ? String(p.price) : '', isNew: false })}>
                            <span className="truncate text-xs">{p.material_name}</span>
                            <span className={`ml-1 shrink-0 text-xs font-bold ${p.price == null ? 'italic text-muted-foreground' : ''}`}>
                              {p.price != null ? inr(p.price) : t('locations.enter_price')}
                            </span>
                          </button>
                        ))}
                        <button className="col-span-full mt-1 flex items-center justify-center gap-1 rounded-lg border border-dashed px-2.5 py-1.5 text-xs text-muted-foreground hover:bg-muted/50"
                                onClick={() => setPriceForm({ name: '', unit: 'kg', value: '', isNew: true })}>
                          <Plus size={12} /> {t('locations.add_price')}
                        </button>
                      </div>
                    )}
                    {priceForm && (
                      <div className="mt-2 rounded-lg border bg-muted/40 p-2.5 text-sm">
                        {priceForm.isNew ? (
                          <input className="input mb-1.5 !py-1.5" placeholder={t('locations.material_name')}
                                 value={priceForm.name} onChange={(e) => setPriceForm({ ...priceForm, name: e.target.value })} />
                        ) : (
                          <div className="mb-1.5 font-medium">{priceForm.name}</div>
                        )}
                        <div className="flex gap-2">
                          <input className="input !py-1.5 w-20 shrink-0" placeholder="kg" value={priceForm.unit} aria-label={t('materials.unit')}
                                 onChange={(e) => setPriceForm({ ...priceForm, unit: e.target.value })} />
                          <input className="input !py-1.5" type="number" min={0} placeholder={t('materials.price_ph')}
                                 value={priceForm.value} onChange={(e) => setPriceForm({ ...priceForm, value: e.target.value })} autoFocus />
                          <button className="btn-primary !py-1.5" disabled={savePrice.isPending || !priceForm.name.trim()} onClick={() => savePrice.mutate()}>{t('common.save')}</button>
                          <button className="btn-secondary !py-1.5" onClick={() => setPriceForm(null)}>{t('common.cancel')}</button>
                        </div>
                      </div>
                    )}
                  </div>
                </div>
              )}
            </div>
          </div>

          {/* Comparison table (FEATURE 4) */}
          {showCompare && compareData && (
            <div className="card overflow-x-auto">
              <div className="mb-2 flex items-center justify-between">
                <h2 className="text-base font-semibold">{t('locations.compare_title')}</h2>
                <button className="text-sm text-muted-foreground hover:underline" onClick={() => setShowCompare(false)}>{t('common.close')}</button>
              </div>
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b bg-muted/50 text-left">
                    <th className="px-3 py-2 font-semibold">{t('locations.factor')}</th>
                    {compareData.locations.map((l: { label: string }) => (
                      <th key={l.label} className="px-3 py-2 font-semibold">{l.label}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {compareData.factors.map((row: CompareRow) => (
                    <tr key={row.factor} className="border-b last:border-0">
                      <td className="px-3 py-2 font-medium">{row.factor}</td>
                      {row.values.map((v, i) => (
                        <td key={i} className="px-3 py-2 tabular-nums">
                          {v == null ? <span className="italic text-muted-foreground">{t('locations.data_unavailable')}</span>
                            : typeof v === 'number' && row.factor !== 'Opportunity Score' ? inr(v) : String(v)}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
              <p className="mt-2 text-xs text-muted-foreground">{compareData.note}</p>
            </div>
          )}
        </>
      )}

      <div className="card bg-muted/50 text-sm text-muted-foreground">{t('locations.data_note')}</div>
    </div>
  )
}
