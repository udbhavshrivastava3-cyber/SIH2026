import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { CheckCircle2, Circle, Plus, RefreshCw, Trash2 } from 'lucide-react'
import { api } from '../api/client'
import { LoadingCard } from '../components/Spinner'
import { ErrorState } from '../components/ErrorState'
import { useBusiness } from '../context/BusinessContext'

const TIMEFRAMES = ['TODAY', 'THIS WEEK', 'THIS MONTH', 'NEXT 3 MONTHS', 'NEXT 6 MONTHS']

interface Item {
  id?: number
  timeframe: string
  title: string
  description?: string
  measurable?: string
  is_done?: boolean
  is_custom?: boolean
}

export default function ActionPlan() {
  const { t } = useTranslation()
  const qc = useQueryClient()
  const { bizId } = useBusiness()
  const [showAdd, setShowAdd] = useState(false)
  const [newItem, setNewItem] = useState({ title: '', timeframe: 'THIS WEEK', description: '' })

  const { data, isLoading, error, refetch, isFetching } = useQuery({
    queryKey: ['action-plan', bizId],
    queryFn: async () => (await api.get(`/business/${bizId}/action-plan`)).data,
    enabled: bizId > 0,
  })

  const invalidate = () => {
    qc.invalidateQueries({ queryKey: ['action-plan'] })
    qc.invalidateQueries({ queryKey: ['health-score'] })
  }

  const toggle = useMutation({
    mutationFn: async ({ id, is_done }: { id: number; is_done: boolean }) =>
      api.patch(`/business/${bizId}/action-plan/items/${id}`, { is_done }),
    onSuccess: invalidate,
  })

  const remove = useMutation({
    mutationFn: async (id: number) => api.delete(`/business/${bizId}/action-plan/items/${id}`),
    onSuccess: invalidate,
  })

  const add = useMutation({
    mutationFn: async () =>
      api.post(`/business/${bizId}/action-plan/items`, {
        title: newItem.title.trim(),
        timeframe: newItem.timeframe,
        description: newItem.description.trim() || null,
      }),
    onSuccess: () => {
      setNewItem({ title: '', timeframe: 'THIS WEEK', description: '' })
      setShowAdd(false)
      invalidate()
    },
  })

  const regenerate = useMutation({
    mutationFn: async () => api.get(`/business/${bizId}/action-plan`),
    onSuccess: invalidate,
  })

  if (bizId === 0) return <ErrorState message={t('dashboard.no_business')} />
  if (isLoading) return <LoadingCard />
  if (error) return <ErrorState onRetry={refetch} />

  const items: Item[] = data?.items || []
  const done = items.filter((i) => i.is_done).length

  const byFrame = TIMEFRAMES.map((f) => ({
    frame: f,
    items: items.filter((i) => i.timeframe === f),
  })).filter((g) => g.items.length > 0)

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1>{t('action_plan.title')}</h1>
          {items.length > 0 && (
            <p className="mt-0.5 text-sm text-muted-foreground">
              {t('action_plan.completed', { count: done, total: items.length })}
            </p>
          )}
        </div>
        <div className="flex gap-2">
          <button className="btn-secondary !py-2 text-sm" onClick={() => setShowAdd(!showAdd)}>
            <Plus size={15} /> {t('action_plan.add_item')}
          </button>
          <button className="btn-secondary !py-2 text-sm" disabled={regenerate.isPending || isFetching}
                  onClick={() => regenerate.mutate()}>
            <RefreshCw size={15} className={regenerate.isPending ? 'animate-spin' : ''} /> {t('action_plan.regenerate')}
          </button>
        </div>
      </div>

      {/* Add custom item */}
      {showAdd && (
        <div className="card space-y-3">
          <div>
            <label className="label">{t('action_plan.item_title')} *</label>
            <input className="input" value={newItem.title}
                   onChange={(e) => setNewItem({ ...newItem, title: e.target.value })} />
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="label">{t('action_plan.title')}</label>
              <select className="input" value={newItem.timeframe}
                      onChange={(e) => setNewItem({ ...newItem, timeframe: e.target.value })}>
                {TIMEFRAMES.map((f) => <option key={f} value={f}>{f}</option>)}
              </select>
            </div>
            <div>
              <label className="label">{t('onboarding.problems')} ({t('common.loading')})</label>
              <input className="input" value={newItem.description}
                     onChange={(e) => setNewItem({ ...newItem, description: e.target.value })} />
            </div>
          </div>
          {add.isError && <div className="text-sm text-destructive">Error</div>}
          <div className="flex gap-2">
            <button className="btn-primary" disabled={add.isPending || !newItem.title.trim()} onClick={() => add.mutate()}>
              {t('common.save')}
            </button>
            <button className="btn-secondary" onClick={() => setShowAdd(false)}>{t('common.cancel')}</button>
          </div>
        </div>
      )}

      {byFrame.length === 0 ? (
        <ErrorState message={t('action_plan.empty')} />
      ) : (
        byFrame.map((g) => (
          <section key={g.frame}>
            <div className="mb-2 flex items-center gap-2">
              <h2 className="text-sm font-bold uppercase tracking-wide text-primary">{g.frame}</h2>
              <span className="text-xs text-muted-foreground">
                {g.items.filter((i) => i.is_done).length}/{g.items.length}
              </span>
              <div className="h-px flex-1 bg-border" />
            </div>
            <div className="grid gap-2.5 md:grid-cols-2">
              {g.items.map((it, i) => (
                <div key={it.id ?? `e-${i}`}
                     className={`card !p-4 transition-opacity ${it.is_done ? 'opacity-60' : ''}`}>
                  <div className="flex items-start gap-2.5">
                    <button
                      className="mt-0.5 shrink-0 text-primary"
                      onClick={() => it.id != null && toggle.mutate({ id: it.id, is_done: !it.is_done })}
                      aria-label={it.is_done ? t('action_plan.mark_undone') : t('action_plan.mark_done')}
                    >
                      {it.is_done ? <CheckCircle2 size={20} className="text-success" /> : <Circle size={20} />}
                    </button>
                    <div className="min-w-0 flex-1">
                      <div className={`font-semibold ${it.is_done ? 'line-through' : ''}`}>{it.title}</div>
                      {it.description && <p className="mt-1 text-sm text-muted-foreground">{it.description}</p>}
                      {it.measurable && (
                        <p className="mt-1 text-xs text-muted-foreground">
                          <b>{t('action_plan.measurable')}:</b> {it.measurable}
                        </p>
                      )}
                    </div>
                    <div className="flex shrink-0 items-center gap-1">
                      {it.is_custom && (
                        <span className="chip bg-accent text-accent-foreground">★</span>
                      )}
                      <button
                        className="rounded-md p-1.5 text-muted-foreground hover:bg-destructive/10 hover:text-destructive"
                        onClick={() => it.id != null && remove.mutate(it.id)}
                        aria-label={t('common.delete')}
                      >
                        <Trash2 size={14} />
                      </button>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </section>
        ))
      )}
    </div>
  )
}
