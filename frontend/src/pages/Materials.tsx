import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { Boxes, CloudDownload, Package, Pencil, Plus, Tag, Trash2, TrendingUp } from 'lucide-react'
import { api, friendlyError } from '../api/client'
import { LoadingCard } from '../components/Spinner'
import { EmptyState, ErrorState } from '../components/ErrorState'
import { useBusiness } from '../context/BusinessContext'
import { inr } from '../utils/format'

interface PricePoint {
  price: number
  source_type: string
  source_name?: string | null
  recorded_at: string
}

interface Material {
  id: number
  name: string
  unit: string
  monthly_quantity: number
  supplier_name?: string | null
  is_custom: boolean
  price: number | null
  price_unit: string
  price_source: string
  price_source_name?: string | null
  price_updated_at?: string | null
  price_change_pct: number | null
  previous_price: number | null
  monthly_cost: number | null
  history: PricePoint[]
  data_label: string
}

interface MaterialsData {
  materials: Material[]
  total_monthly_cost: number
  materials_count: number
  priced_count: number
  unpriced_count: number
  top_cost_material: { name: string; monthly_cost: number; share_pct: number | null } | null
  has_priced_data: boolean
  data_note: string
}

const EMPTY_MAT = { name: '', unit: 'kg', monthly_quantity: '', supplier_name: '' }
const EMPTY_PRICE = { price: '', source_type: 'USER_ENTERED', source_name: '' }

/** Data-source chip: honest label per FEATURE 10 */
function SourceChip({ label }: { label: string }) {
  const styles: Record<string, string> = {
    'USER ENTERED': 'bg-primary/10 text-primary',
    LIVE: 'bg-success/10 text-success',
    ESTIMATED: 'bg-saffron-500/10 text-saffron-600 dark:text-saffron-400',
    UNAVAILABLE: 'bg-muted text-muted-foreground',
  }
  return <span className={`chip ${styles[label] || 'bg-muted text-muted-foreground'}`}>{label}</span>
}

export default function Materials() {
  const { t } = useTranslation()
  const qc = useQueryClient()
  const { bizId } = useBusiness()
  const [editing, setEditing] = useState<number | null>(null)
  const [showMatForm, setShowMatForm] = useState(false)
  const [matForm, setMatForm] = useState({ ...EMPTY_MAT })
  const [priceFor, setPriceFor] = useState<number | null>(null)
  const [priceForm, setPriceForm] = useState({ ...EMPTY_PRICE })
  const [showSuppliers, setShowSuppliers] = useState(false)
  const [supplierForm, setSupplierForm] = useState({ name: '', materials_supplied: '', phone: '', location: '' })
  const [showLive, setShowLive] = useState(false)
  const [liveChecked, setLiveChecked] = useState<Set<number>>(new Set())

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['raw-materials', bizId],
    queryFn: async () => (await api.get(`/business/${bizId}/raw-materials`)).data as MaterialsData,
    enabled: bizId > 0,
  })

  const { data: suppliers } = useQuery({
    queryKey: ['suppliers', bizId],
    queryFn: async () => (await api.get(`/business/${bizId}/raw-materials/suppliers/list`)).data,
    enabled: bizId > 0,
  })

  const { data: sync } = useQuery({
    queryKey: ['mat-sync', bizId],
    queryFn: async () => (await api.get(`/business/${bizId}/raw-materials/sync-financials`)).data,
    enabled: bizId > 0 && (data?.priced_count ?? 0) > 0,
  })

  // Live mandi prices (Agmarknet) — only fetched when the user asks.
  const { data: live, isFetching: liveLoading, refetch: refetchLive } = useQuery({
    queryKey: ['live-prices', bizId],
    queryFn: async () => (await api.get(`/business/${bizId}/raw-materials/live-prices/suggestions`)).data,
    enabled: bizId > 0 && showLive,
    staleTime: 5 * 60 * 1000, // feed is rate-limited; don't refetch casually
  })

  const invalidate = () => {
    qc.invalidateQueries({ queryKey: ['raw-materials'] })
    qc.invalidateQueries({ queryKey: ['mat-sync'] })
    qc.invalidateQueries({ queryKey: ['risks'] })
  }

  const saveMat = useMutation({
    mutationFn: async () => {
      const payload = {
        name: matForm.name.trim(),
        unit: matForm.unit || 'kg',
        monthly_quantity: matForm.monthly_quantity === '' ? 0 : Number(matForm.monthly_quantity),
        supplier_name: matForm.supplier_name || null,
      }
      if (editing) await api.put(`/business/${bizId}/raw-materials/${editing}`, payload)
      else await api.post(`/business/${bizId}/raw-materials`, payload)
    },
    onSuccess: () => {
      setShowMatForm(false)
      setEditing(null)
      setMatForm({ ...EMPTY_MAT })
      invalidate()
    },
  })

  const delMat = useMutation({
    mutationFn: async (id: number) => api.delete(`/business/${bizId}/raw-materials/${id}`),
    onSuccess: invalidate,
  })

  const savePrice = useMutation({
    mutationFn: async (id: number) => {
      await api.post(`/business/${bizId}/raw-materials/${id}/price`, {
        price: Number(priceForm.price),
        source_type: priceForm.source_type,
        source_name: priceForm.source_name || null,
      })
    },
    onSuccess: () => {
      setPriceFor(null)
      setPriceForm({ ...EMPTY_PRICE })
      invalidate()
    },
  })

  const applyTemplate = useMutation({
    mutationFn: async () => api.post(`/business/${bizId}/raw-materials/apply-template`),
    onSuccess: invalidate,
  })

  const applyFinancials = useMutation({
    mutationFn: async () => api.post(`/business/${bizId}/raw-materials/sync-financials/apply`),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['mat-sync'] })
      qc.invalidateQueries({ queryKey: ['financials-latest'] })
    },
  })

  const applyLive = useMutation({
    mutationFn: async () => api.post(`/business/${bizId}/raw-materials/live-prices/apply`, {
      material_ids: [...liveChecked],
    }),
    onSuccess: () => {
      setLiveChecked(new Set())
      setShowLive(false)
      invalidate()
      refetchLive()
    },
  })

  const addSupplier = useMutation({
    mutationFn: async () => api.post(`/business/${bizId}/raw-materials/suppliers`, {
      name: supplierForm.name,
      materials_supplied: supplierForm.materials_supplied || null,
      phone: supplierForm.phone || null,
      location: supplierForm.location || null,
    }),
    onSuccess: () => {
      setSupplierForm({ name: '', materials_supplied: '', phone: '', location: '' })
      qc.invalidateQueries({ queryKey: ['suppliers'] })
    },
  })

  const delSupplier = useMutation({
    mutationFn: async (id: number) => api.delete(`/business/${bizId}/raw-materials/suppliers/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['suppliers'] }),
  })

  if (bizId === 0) return <ErrorState message={t('dashboard.no_business')} />
  if (isLoading) return <LoadingCard />
  if (error) return <ErrorState message={friendlyError(error)} onRetry={refetch} />

  const items = data?.materials ?? []

  const openEdit = (m: Material) => {
    setEditing(m.id)
    setMatForm({ name: m.name, unit: m.unit, monthly_quantity: String(m.monthly_quantity), supplier_name: m.supplier_name || '' })
    setShowMatForm(true)
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1>{t('materials.title')}</h1>
          <p className="mt-0.5 text-base text-muted-foreground">{t('materials.subtitle')}</p>
        </div>
        <div className="flex gap-2">
          <button className="btn-secondary" onClick={() => applyTemplate.mutate()} disabled={applyTemplate.isPending}>
            <Boxes size={16} /> {t('materials.use_template')}
          </button>
          <button className="btn-primary" onClick={() => { setShowMatForm(!showMatForm); setEditing(null); setMatForm({ ...EMPTY_MAT }) }}>
            <Plus size={16} /> {t('materials.add_material')}
          </button>
        </div>
      </div>

      {/* Summary metrics */}
      {items.length > 0 && (
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          <div className="card py-4">
            <div className="stat-label">{t('materials.materials')}</div>
            <div className="stat-value mt-1">{data!.materials_count}</div>
          </div>
          <div className="card py-4">
            <div className="stat-label">{t('materials.total_monthly')}</div>
            <div className="stat-value mt-1">{inr(data!.total_monthly_cost)}</div>
          </div>
          <div className="card py-4">
            <div className="stat-label">{t('materials.priced')}</div>
            <div className="stat-value mt-1">{data!.priced_count}/{data!.materials_count}</div>
          </div>
          <div className="card py-4">
            <div className="stat-label">{t('materials.top_cost')}</div>
            <div className="mt-1 truncate text-lg font-bold" title={data!.top_cost_material?.name}>
              {data!.top_cost_material?.name ?? '—'}
            </div>
          </div>
        </div>
      )}

      {/* Add/edit material form */}
      {showMatForm && (
        <div className="card">
          <h2 className="text-base font-semibold">{editing ? t('materials.edit_material') : t('materials.add_material')}</h2>
          <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <div>
              <label className="label">{t('materials.name')} *</label>
              <input className="input" value={matForm.name} onChange={(e) => setMatForm({ ...matForm, name: e.target.value })} />
            </div>
            <div>
              <label className="label">{t('materials.unit')}</label>
              <input className="input" placeholder="kg, litre, unit…" value={matForm.unit} onChange={(e) => setMatForm({ ...matForm, unit: e.target.value })} />
            </div>
            <div>
              <label className="label">{t('materials.monthly_qty')}</label>
              <input className="input" type="number" min={0} inputMode="decimal" value={matForm.monthly_quantity}
                     onChange={(e) => setMatForm({ ...matForm, monthly_quantity: e.target.value })} />
            </div>
            <div>
              <label className="label">{t('materials.supplier')}</label>
              <input className="input" value={matForm.supplier_name} onChange={(e) => setMatForm({ ...matForm, supplier_name: e.target.value })} />
            </div>
          </div>
          {saveMat.isError && <div className="mt-2 text-sm text-destructive">{friendlyError(saveMat.error)}</div>}
          <div className="mt-4 flex gap-2">
            <button className="btn-primary" disabled={saveMat.isPending || !matForm.name.trim()} onClick={() => saveMat.mutate()}>
              {t('common.save')}
            </button>
            <button className="btn-secondary" onClick={() => { setShowMatForm(false); setEditing(null) }}>
              {t('common.cancel')}
            </button>
          </div>
        </div>
      )}

      {/* Material table */}
      {items.length === 0 ? (
        <EmptyState icon="📦" message={t('materials.no_materials')} />
      ) : (
        <div className="card overflow-x-auto !p-0">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b bg-muted/50 text-left">
                <th className="px-4 py-3 font-semibold">{t('materials.name')}</th>
                <th className="px-4 py-3 font-semibold">{t('materials.price')}</th>
                <th className="px-4 py-3 font-semibold">{t('materials.monthly_qty')}</th>
                <th className="px-4 py-3 font-semibold">{t('materials.monthly_cost')}</th>
                <th className="px-4 py-3 font-semibold">{t('materials.source')}</th>
                <th className="px-4 py-3" />
              </tr>
            </thead>
            <tbody>
              {items.map((m) => (
                <tr key={m.id} className="border-b align-top last:border-0 hover:bg-muted/40">
                  <td className="px-4 py-3">
                    <div className="flex items-center gap-2 font-medium">
                      <Tag size={14} className="text-primary" /> {m.name}
                    </div>
                    <div className="text-xs text-muted-foreground">
                      {m.unit}{m.supplier_name ? ` · ${m.supplier_name}` : ''}
                    </div>
                    {/* Price trend (real history only — FEATURE 6) */}
                    {m.history.length >= 2 && m.price_change_pct != null && (
                      <div className={`mt-1 flex items-center gap-1 text-xs font-medium ${m.price_change_pct > 0 ? 'text-destructive' : 'text-success'}`}>
                        <TrendingUp size={12} className={m.price_change_pct < 0 ? 'rotate-180' : ''} />
                        {m.price_change_pct > 0 ? '+' : ''}{m.price_change_pct}% ({m.previous_price != null ? inr(m.previous_price) : '—'} → {inr(m.price!)})
                      </div>
                    )}
                    {/* Inline price form */}
                    {priceFor === m.id && (
                      <div className="mt-2 rounded-lg border bg-muted/40 p-2.5">
                        <div className="grid gap-2 sm:grid-cols-3">
                          <input className="input !py-1.5 text-sm" type="number" min={0} placeholder={t('materials.price_ph')}
                                 value={priceForm.price} onChange={(e) => setPriceForm({ ...priceForm, price: e.target.value })} />
                          <select className="input !py-1.5 text-sm" value={priceForm.source_type}
                                  onChange={(e) => setPriceForm({ ...priceForm, source_type: e.target.value })}>
                            <option value="USER_ENTERED">{t('materials.src_user')}</option>
                            <option value="LIVE_API">{t('materials.src_live')}</option>
                            <option value="ESTIMATED">{t('materials.src_estimated')}</option>
                          </select>
                          <input className="input !py-1.5 text-sm" placeholder={t('materials.src_name_ph')}
                                 value={priceForm.source_name} onChange={(e) => setPriceForm({ ...priceForm, source_name: e.target.value })} />
                        </div>
                        {savePrice.isError && <div className="mt-1 text-xs text-destructive">{friendlyError(savePrice.error)}</div>}
                        <div className="mt-2 flex gap-1.5">
                          <button className="btn-primary !py-1 text-xs" disabled={savePrice.isPending || priceForm.price === ''}
                                  onClick={() => savePrice.mutate(m.id)}>{t('common.save')}</button>
                          <button className="btn-secondary !py-1 text-xs" onClick={() => setPriceFor(null)}>{t('common.cancel')}</button>
                        </div>
                      </div>
                    )}
                  </td>
                  <td className="px-4 py-3 tabular-nums">
                    {m.price != null ? <>{inr(m.price)}<span className="text-xs text-muted-foreground">/{m.price_unit}</span></> : (
                      <span className="text-xs italic text-muted-foreground">{t('materials.price_unavailable')}</span>
                    )}
                  </td>
                  <td className="px-4 py-3 tabular-nums">{m.monthly_quantity > 0 ? `${m.monthly_quantity} ${m.unit}` : '—'}</td>
                  <td className="px-4 py-3 font-semibold tabular-nums">
                    {m.monthly_cost != null ? inr(m.monthly_cost) : <span className="text-xs italic text-muted-foreground">—</span>}
                  </td>
                  <td className="px-4 py-3">
                    <SourceChip label={m.data_label} />
                    {m.price_source_name && <div className="mt-1 text-xs text-muted-foreground">{m.price_source_name}</div>}
                    {m.price_updated_at && <div className="text-[11px] text-muted-foreground">{new Date(m.price_updated_at).toLocaleDateString()}</div>}
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex justify-end gap-1">
                      <button className="rounded-md p-1.5 text-muted-foreground hover:bg-muted hover:text-foreground"
                              onClick={() => { setPriceFor(priceFor === m.id ? null : m.id); setPriceForm({ ...EMPTY_PRICE }) }}
                              title={t('materials.record_price')} aria-label={t('materials.record_price')}>
                        <span className="text-xs font-semibold">₹</span>
                      </button>
                      <button className="rounded-md p-1.5 text-muted-foreground hover:bg-muted hover:text-foreground"
                              onClick={() => openEdit(m)} aria-label={t('common.edit')}>
                        <Pencil size={14} />
                      </button>
                      <button className="rounded-md p-1.5 text-muted-foreground hover:bg-destructive/10 hover:text-destructive"
                              onClick={() => delMat.mutate(m.id)} aria-label={t('common.delete')}>
                        <Trash2 size={14} />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Live mandi prices (data.gov.in) — user-initiated, honestly labelled */}
      <div className="card">
        <div className="flex items-center justify-between gap-2">
          <div>
            <h2 className="flex items-center gap-2 text-base font-semibold"><CloudDownload size={16} /> {t('materials.live_title')}</h2>
            <p className="text-xs text-muted-foreground">{t('materials.live_sub')}</p>
          </div>
          <button className="btn-secondary !py-2 text-sm" onClick={() => setShowLive(!showLive)} disabled={liveLoading}>
            {liveLoading ? '…' : showLive ? t('common.close') : t('materials.live_fetch')}
          </button>
        </div>
        {showLive && (
          live?.results?.length ? (
            <>
              <div className="mt-3 space-y-1.5">
                {live.results.map((r: { material_id: number; name: string; unit: string; live_price: number | null; available: boolean; reason: string | null; source_name?: string }) => (
                  <div key={r.material_id} className="flex items-center justify-between gap-2 rounded-lg border px-3 py-2 text-sm">
                    <div className="min-w-0">
                      <div className="font-medium">{r.name}</div>
                      {r.available && r.source_name && <div className="truncate text-xs text-muted-foreground">{r.source_name}</div>}
                      {!r.available && r.reason && <div className="text-xs italic text-muted-foreground">{r.reason}</div>}
                    </div>
                    <div className="flex shrink-0 items-center gap-2">
                      {r.available ? (
                        <>
                          <span className="font-bold tabular-nums">{inr(r.live_price!)}/{r.unit}</span>
                          <input type="checkbox" checked={liveChecked.has(r.material_id)}
                                 onChange={() => setLiveChecked((prev) => {
                                   const next = new Set(prev)
                                   if (next.has(r.material_id)) next.delete(r.material_id)
                                   else next.add(r.material_id)
                                   return next
                                 })} />
                        </>
                      ) : (
                        <span className="chip bg-muted text-muted-foreground">{t('materials.live_unavailable')}</span>
                      )}
                    </div>
                  </div>
                ))}
              </div>
              <div className="mt-3 flex flex-wrap items-center gap-2">
                <button className="btn-primary" disabled={applyLive.isPending || liveChecked.size === 0}
                        onClick={() => applyLive.mutate()}>
                  {t('materials.live_apply', { count: liveChecked.size })}
                </button>
                <span className="text-xs text-muted-foreground">{live.source}</span>
              </div>
              {applyLive.isError && <div className="mt-2 text-sm text-destructive">{friendlyError(applyLive.error)}</div>}
            </>
          ) : (
            <p className="mt-3 text-sm text-muted-foreground">{t('materials.live_none')}</p>
          )
        )}
      </div>

      {/* Apply to financials (FEATURE 7) */}
      {sync && (
        <div className="card">
          <h2 className="text-base font-semibold">{t('materials.sync_title')}</h2>
          <div className="mt-2 grid gap-3 sm:grid-cols-3">
            <div className="rounded-lg bg-muted/60 px-3 py-2">
              <div className="text-xs text-muted-foreground">{t('materials.in_financials')}</div>
              <div className="font-bold">{inr(sync.current_raw_materials_in_financials)}</div>
            </div>
            <div className="rounded-lg bg-muted/60 px-3 py-2">
              <div className="text-xs text-muted-foreground">{t('materials.from_materials')}</div>
              <div className="font-bold">{inr(sync.calculated_from_materials)}</div>
            </div>
            <div className="rounded-lg bg-muted/60 px-3 py-2">
              <div className="text-xs text-muted-foreground">{t('materials.difference')}</div>
              <div className={`font-bold ${sync.difference === 0 ? '' : sync.difference > 0 ? 'text-saffron-600 dark:text-saffron-400' : 'text-success'}`}>
                {sync.difference >= 0 ? '+' : ''}{inr(sync.difference)}
              </div>
            </div>
          </div>
          {sync.recomputed_projection && (
            <div className="mt-3 flex flex-wrap gap-3 text-sm">
              <span className="text-muted-foreground">{t('materials.preview_profit')}:</span>
              <span className={`font-bold ${sync.recomputed_projection.net_profit >= 0 ? 'text-success' : 'text-destructive'}`}>
                {inr(sync.recomputed_projection.net_profit)}
              </span>
              <span className="text-muted-foreground">{t('materials.preview_margin')}:</span>
              <span className="font-bold">{sync.recomputed_projection.profit_margin}%</span>
            </div>
          )}
          <button className="btn-primary mt-3" disabled={applyFinancials.isPending} onClick={() => applyFinancials.mutate()}>
            {t('materials.apply')}
          </button>
          <p className="mt-2 text-xs text-muted-foreground">{sync.data_note}</p>
        </div>
      )}

      {/* Suppliers */}
      <div className="card">
        <div className="flex items-center justify-between">
          <h2 className="flex items-center gap-2 text-base font-semibold"><Package size={16} /> {t('materials.suppliers')}</h2>
          <button className="btn-secondary !py-2 text-sm" onClick={() => setShowSuppliers(!showSuppliers)}>
            <Plus size={15} /> {t('materials.add_supplier')}
          </button>
        </div>
        {showSuppliers && (
          <div className="mt-3 grid gap-3 rounded-lg border bg-muted/40 p-3 sm:grid-cols-2 lg:grid-cols-4">
            <div>
              <label className="label">{t('materials.supplier_name')} *</label>
              <input className="input" value={supplierForm.name} onChange={(e) => setSupplierForm({ ...supplierForm, name: e.target.value })} />
            </div>
            <div>
              <label className="label">{t('materials.supplier_materials')}</label>
              <input className="input" value={supplierForm.materials_supplied} onChange={(e) => setSupplierForm({ ...supplierForm, materials_supplied: e.target.value })} />
            </div>
            <div>
              <label className="label">{t('materials.supplier_phone')}</label>
              <input className="input" value={supplierForm.phone} onChange={(e) => setSupplierForm({ ...supplierForm, phone: e.target.value })} />
            </div>
            <div>
              <label className="label">{t('materials.supplier_location')}</label>
              <input className="input" value={supplierForm.location} onChange={(e) => setSupplierForm({ ...supplierForm, location: e.target.value })} />
            </div>
            {addSupplier.isError && <div className="text-sm text-destructive sm:col-span-2 lg:col-span-4">{friendlyError(addSupplier.error)}</div>}
            <div className="sm:col-span-2 lg:col-span-4">
              <button className="btn-primary" disabled={addSupplier.isPending || !supplierForm.name.trim()} onClick={() => addSupplier.mutate()}>
                {t('common.save')}
              </button>
            </div>
          </div>
        )}
        {(!suppliers || suppliers.length === 0) ? (
          <p className="mt-3 text-sm text-muted-foreground">{t('materials.no_suppliers')}</p>
        ) : (
          <div className="mt-3 grid gap-2 md:grid-cols-2">
            {suppliers.map((s: { id: number; name: string; materials_supplied?: string | null; phone?: string | null; location?: string | null }) => (
              <div key={s.id} className="flex items-start justify-between gap-2 rounded-lg border p-3">
                <div>
                  <div className="font-semibold">{s.name}</div>
                  <div className="text-xs text-muted-foreground">
                    {[s.materials_supplied, s.phone, s.location].filter(Boolean).join(' · ')}
                  </div>
                </div>
                <button className="text-xs font-medium text-destructive hover:underline" onClick={() => delSupplier.mutate(s.id)}>
                  {t('common.delete')}
                </button>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Data transparency note (FEATURE 10) */}
      <div className="card bg-muted/50 text-sm text-muted-foreground">
        {t('materials.data_note')}
      </div>

      {/* Quick-fill helper for unpriced materials */}
      {(data?.unpriced_count ?? 0) > 0 && (
        <div className="card border border-saffron-500/30 bg-saffron-500/5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="text-sm">
              <span className="font-semibold">{t('materials.unpriced_title', { count: data!.unpriced_count })}</span>
              <span className="text-muted-foreground"> — {t('materials.unpriced_hint')}</span>
            </div>
            <button className="btn-secondary !py-2 text-sm" onClick={() => {
              const first = data!.materials.find((m) => m.price == null)
              if (first) setPriceFor(first.id)
              setPriceForm({ ...EMPTY_PRICE })
              window.scrollTo({ top: 0, behavior: 'smooth' })
            }}>
              {t('materials.enter_prices')}
            </button>
          </div>
        </div>
      )}
    </div>
  )
}
