import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { Pencil, Plus, Tag, Trash2 } from 'lucide-react'
import { api, friendlyError } from '../api/client'
import { LoadingCard } from '../components/Spinner'
import { ErrorState, EmptyState } from '../components/ErrorState'
import { useBusiness } from '../context/BusinessContext'
import { inr } from '../utils/format'

interface Product {
  id: number
  name: string
  category?: string | null
  unit?: string | null
  purchase_price: number
  selling_price: number
  quantity?: number | null
  stock?: number | null
  notes?: string | null
  profit_per_unit: number
  margin_pct: number
}

const EMPTY_FORM = {
  name: '', category: '', unit: '', purchase_price: '', selling_price: '', quantity: '', stock: '', notes: '',
}

export default function Prices() {
  const { t } = useTranslation()
  const qc = useQueryClient()
  const { bizId } = useBusiness()
  const [showForm, setShowForm] = useState(false)
  const [editingId, setEditingId] = useState<number | null>(null)
  const [form, setForm] = useState({ ...EMPTY_FORM })
  const [formError, setFormError] = useState('')

  const { data: products, isLoading, error, refetch } = useQuery({
    queryKey: ['products', bizId],
    queryFn: async () => (await api.get(`/business/${bizId}/products`)).data as Product[],
    enabled: bizId > 0,
  })

  const save = useMutation({
    mutationFn: async () => {
      const payload = {
        name: form.name.trim(),
        category: form.category || null,
        unit: form.unit || null,
        purchase_price: form.purchase_price === '' ? 0 : Number(form.purchase_price),
        selling_price: form.selling_price === '' ? 0 : Number(form.selling_price),
        quantity: form.quantity === '' ? null : Number(form.quantity),
        stock: form.stock === '' ? null : Number(form.stock),
        notes: form.notes || null,
      }
      if (editingId) await api.put(`/business/${bizId}/products/${editingId}`, payload)
      else await api.post(`/business/${bizId}/products`, payload)
    },
    onSuccess: () => {
      setShowForm(false)
      setEditingId(null)
      setForm({ ...EMPTY_FORM })
      qc.invalidateQueries({ queryKey: ['products'] })
    },
  })

  const del = useMutation({
    mutationFn: async (id: number) => api.delete(`/business/${bizId}/products/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['products'] }),
  })

  if (bizId === 0) return <ErrorState message={t('dashboard.no_business')} />
  if (isLoading) return <LoadingCard />
  if (error) return <ErrorState message={friendlyError(error)} onRetry={refetch} />

  const items = products || []
  const avgMargin = items.length
    ? Math.round((items.reduce((s, p) => s + p.margin_pct, 0) / items.length) * 10) / 10
    : null
  const best = items.length ? items.reduce((a, b) => (b.margin_pct > a.margin_pct ? b : a)) : null

  const openEdit = (p: Product) => {
    setEditingId(p.id)
    setForm({
      name: p.name,
      category: p.category || '',
      unit: p.unit || '',
      purchase_price: String(p.purchase_price ?? ''),
      selling_price: String(p.selling_price ?? ''),
      quantity: p.quantity != null ? String(p.quantity) : '',
      stock: p.stock != null ? String(p.stock) : '',
      notes: p.notes || '',
    })
    setShowForm(true)
  }

  const previewProfit =
    form.selling_price !== '' && form.purchase_price !== ''
      ? Number(form.selling_price) - Number(form.purchase_price)
      : null
  const previewMargin =
    previewProfit != null && Number(form.selling_price) > 0
      ? Math.round((previewProfit / Number(form.selling_price)) * 1000) / 10
      : null

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1>{t('prices.title')}</h1>
          <p className="mt-0.5 text-base text-muted-foreground">{t('prices.subtitle')}</p>
        </div>
        <button className="btn-primary" onClick={() => { setShowForm(!showForm); setEditingId(null); setForm({ ...EMPTY_FORM }) }}>
          <Plus size={16} /> {t('prices.add_product')}
        </button>
      </div>

      {/* Summary */}
      {items.length > 0 && (
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-3">
          <div className="card py-4">
            <div className="stat-label">{t('nav.prices')}</div>
            <div className="stat-value mt-1">{items.length}</div>
          </div>
          <div className="card py-4">
            <div className="stat-label">{t('prices.avg_margin')}</div>
            <div className="stat-value mt-1">{avgMargin}%</div>
          </div>
          <div className="card col-span-2 py-4 lg:col-span-1">
            <div className="stat-label">{t('prices.best_product')}</div>
            <div className="mt-1 flex items-baseline gap-2">
              <span className="text-lg font-bold">{best?.name}</span>
              <span className="chip bg-success/10 text-success">{best?.margin_pct}%</span>
            </div>
          </div>
        </div>
      )}

      {/* Add/edit form */}
      {showForm && (
        <div className="card">
          <h2 className="text-base font-semibold">{editingId ? t('prices.edit_product') : t('prices.add_product')}</h2>
          <div className="mt-3 grid gap-3 sm:grid-cols-2">
            <div>
              <label className="label">{t('prices.name')} *</label>
              <input className="input" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
            </div>
            <div>
              <label className="label">{t('prices.category')}</label>
              <input className="input" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })} />
            </div>
            <div>
              <label className="label">{t('prices.purchase_price')}</label>
              <input className="input" type="number" min={0} inputMode="decimal" value={form.purchase_price}
                     onChange={(e) => setForm({ ...form, purchase_price: e.target.value })} />
            </div>
            <div>
              <label className="label">{t('prices.selling_price')}</label>
              <input className="input" type="number" min={0} inputMode="decimal" value={form.selling_price}
                     onChange={(e) => setForm({ ...form, selling_price: e.target.value })} />
            </div>
            <div>
              <label className="label">{t('prices.unit')}</label>
              <input className="input" placeholder="kg, piece, pack…" value={form.unit}
                     onChange={(e) => setForm({ ...form, unit: e.target.value })} />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="label">{t('prices.quantity')}</label>
                <input className="input" type="number" min={0} value={form.quantity}
                       onChange={(e) => setForm({ ...form, quantity: e.target.value })} />
              </div>
              <div>
                <label className="label">{t('prices.stock')}</label>
                <input className="input" type="number" min={0} value={form.stock}
                       onChange={(e) => setForm({ ...form, stock: e.target.value })} />
              </div>
            </div>
          </div>

          {/* Live profit preview */}
          {previewProfit != null && (
            <div className="mt-3 flex flex-wrap items-center gap-3 rounded-lg bg-muted/60 px-4 py-2.5 text-sm">
              <span className="font-medium">{t('prices.profit_per_unit')}:</span>
              <span className={`font-bold ${previewProfit >= 0 ? 'text-success' : 'text-destructive'}`}>
                {inr(previewProfit)}{form.unit ? `/${form.unit}` : ''}
              </span>
              {previewMargin != null && (
                <>
                  <span className="font-medium">{t('prices.margin')}:</span>
                  <span className={`chip ${previewMargin >= 0 ? 'bg-success/10 text-success' : 'bg-destructive/10 text-destructive'}`}>
                    {previewMargin}%
                  </span>
                </>
              )}
            </div>
          )}

          {save.isError && <div className="mt-2 text-sm text-destructive">{friendlyError(save.error)}</div>}
          <div className="mt-4 flex gap-2">
            <button className="btn-primary" disabled={save.isPending || !form.name.trim()} onClick={() => save.mutate()}>
              {t('prices.save')}
            </button>
            <button className="btn-secondary" onClick={() => { setShowForm(false); setEditingId(null); setFormError('') }}>
              {t('common.cancel')}
            </button>
          </div>
        </div>
      )}

      {/* Product table */}
      {items.length === 0 && !showForm ? (
        <EmptyState icon="🏷️" message={t('prices.no_products')} />
      ) : items.length > 0 ? (
        <div className="card overflow-x-auto !p-0">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b bg-muted/50 text-left">
                <th className="px-4 py-3 font-semibold">{t('prices.name')}</th>
                <th className="px-4 py-3 font-semibold">{t('prices.purchase_price')}</th>
                <th className="px-4 py-3 font-semibold">{t('prices.selling_price')}</th>
                <th className="px-4 py-3 font-semibold">{t('prices.profit_per_unit')}</th>
                <th className="px-4 py-3 font-semibold">{t('prices.margin')}</th>
                <th className="px-4 py-3" />
              </tr>
            </thead>
            <tbody>
              {items.map((p) => (
                <tr key={p.id} className="border-b last:border-0 hover:bg-muted/40">
                  <td className="px-4 py-3">
                    <div className="flex items-center gap-2 font-medium">
                      <Tag size={14} className="text-primary" />
                      {p.name}
                      {p.unit && <span className="text-xs text-muted-foreground">({p.unit})</span>}
                    </div>
                    {p.category && <div className="text-xs text-muted-foreground">{p.category}</div>}
                  </td>
                  <td className="px-4 py-3 tabular-nums">{inr(p.purchase_price)}</td>
                  <td className="px-4 py-3 tabular-nums">{inr(p.selling_price)}</td>
                  <td className={`px-4 py-3 font-semibold tabular-nums ${p.profit_per_unit >= 0 ? 'text-success' : 'text-destructive'}`}>
                    {inr(p.profit_per_unit)}
                  </td>
                  <td className="px-4 py-3">
                    <span className={`chip ${p.margin_pct >= 15 ? 'bg-success/10 text-success' : p.margin_pct >= 5 ? 'bg-saffron-500/10 text-saffron-600 dark:text-saffron-400' : 'bg-destructive/10 text-destructive'}`}>
                      {p.margin_pct}%
                    </span>
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex justify-end gap-1">
                      <button className="rounded-md p-1.5 text-muted-foreground hover:bg-muted hover:text-foreground" onClick={() => openEdit(p)} aria-label={t('common.edit')}>
                        <Pencil size={14} />
                      </button>
                      <button className="rounded-md p-1.5 text-muted-foreground hover:bg-destructive/10 hover:text-destructive" onClick={() => del.mutate(p.id)} aria-label={t('common.delete')}>
                        <Trash2 size={14} />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
    </div>
  )
}
