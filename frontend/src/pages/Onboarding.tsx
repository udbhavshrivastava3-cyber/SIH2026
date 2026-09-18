import { useEffect, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Lightbulb, Rocket, Store, TrendingUp, AlertTriangle, Building2 } from 'lucide-react'
import { api, friendlyError } from '../api/client'
import { Spinner } from '../components/Spinner'
import MapPicker from '../components/MapPicker'
import { useBusiness } from '../context/BusinessContext'

interface BusinessForm {
  name: string
  description: string
  stage: string
  category_id: number | null
  state: string
  district: string
  block: string
  village: string
  products_services: string
  investment_available: number | string
  monthly_sales: number | string
  monthly_expenses: number | string
  customers_per_month: number | string
  employees: number | string
  current_problems: string
  goals: string
  funding_requirement: number | string
  latitude: number | null
  longitude: number | null
}

const EMPTY: BusinessForm = {
  name: '', description: '', stage: '', category_id: null, state: '', district: '', block: '', village: '',
  products_services: '', investment_available: '', monthly_sales: '', monthly_expenses: '',
  customers_per_month: '', employees: '', current_problems: '', goals: '', funding_requirement: '',
  latitude: null, longitude: null,
}

const STAGES = [
  { value: 'IDEA', icon: Lightbulb },
  { value: 'STARTING', icon: Rocket },
  { value: 'EXISTING', icon: Store },
  { value: 'EXPANSION', icon: TrendingUp },
  { value: 'STRUGGLING', icon: AlertTriangle },
]

const num = (v: number | string) => (v === '' || v == null ? 0 : Number(v))

export default function Onboarding() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const qc = useQueryClient()
  const [params] = useSearchParams()
  const isNew = params.get('new') === '1'
  const { business: currentBiz, refreshAll } = useBusiness()

  const [step, setStep] = useState(0)
  const [form, setForm] = useState<BusinessForm>(EMPTY)
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)
  /** business_id being edited: existing business unless the user explicitly adds a new one. */
  const [editId, setEditId] = useState<number | null>(null)

  const { data: cats } = useQuery({
    queryKey: ['categories'],
    queryFn: async () => (await api.get('/business/categories')).data,
  })

  const { data: existing, isSuccess } = useQuery({
    queryKey: ['my-business'],
    queryFn: async () => (await api.get('/business/me')).data,
  })

  useEffect(() => {
    if (!isSuccess) return
    // "Add new" starts blank; editing the currently selected business prefills.
    if (isNew && !currentBiz) {
      setEditId(null)
      return
    }
    if (isNew) {
      setEditId(null)
      setForm(EMPTY)
      return
    }
    if (existing && existing.id > 0) {
      setEditId(existing.id)
      setForm({
        name: existing.name || '',
        description: existing.description || '',
        stage: existing.stage || '',
        category_id: existing.category_id || null,
        state: existing.state || '',
        district: existing.district || '',
        block: existing.block || '',
        village: existing.village || '',
        products_services: existing.products_services || '',
        investment_available: existing.investment_available || '',
        monthly_sales: existing.monthly_sales || '',
        monthly_expenses: existing.monthly_expenses || '',
        customers_per_month: existing.customers_per_month || '',
        employees: existing.employees || '',
        current_problems: existing.current_problems || '',
        goals: existing.goals || '',
        funding_requirement: existing.funding_requirement || '',
        latitude: existing.latitude ?? null,
        longitude: existing.longitude ?? null,
      })
    }
  }, [isSuccess, existing?.id, isNew, currentBiz?.id])

  const set = (k: keyof BusinessForm, v: string | number | null) =>
    setForm((f) => ({ ...f, [k]: v }))

  const save = async () => {
    setError('')
    if (!form.name.trim()) {
      setError(t('onboarding.name'))
      return
    }
    if (!form.stage) {
      setError(t('onboarding.stage'))
      return
    }
    setSaving(true)
    try {
      await api.post('/business/onboarding', {
        ...form,
        // editId is the single source of truth: an id updates that business;
        // explicit null (with the marker) forces CREATE — "Add New Business".
        business_id: editId,
        business_id_provided: true,
        name: form.name.trim(),
        stage: form.stage,
        category_id: form.category_id,
        investment_available: num(form.investment_available),
        monthly_sales: num(form.monthly_sales),
        monthly_expenses: num(form.monthly_expenses),
        customers_per_month: num(form.customers_per_month),
        employees: num(form.employees),
        funding_requirement: num(form.funding_requirement),
        latitude: form.latitude,
        longitude: form.longitude,
      })
      refreshAll()
      navigate('/')
    } catch (err) {
      setError(friendlyError(err))
    } finally {
      setSaving(false)
    }
  }

  const steps = [
    // Step 0: basics
    <div key="s0" className="space-y-4">
      <div>
        <label className="label" htmlFor="biz-name">{t('onboarding.name')} *</label>
        <input id="biz-name" className="input" value={form.name} onChange={(e) => set('name', e.target.value)}
               placeholder={t('onboarding.name_ph')} />
      </div>
      <div>
        <label className="label" htmlFor="biz-desc">{t('onboarding.description')}</label>
        <textarea id="biz-desc" className="input" rows={2} value={form.description}
                  onChange={(e) => set('description', e.target.value)} />
      </div>
      <div>
        <label className="label">{t('onboarding.stage')} *</label>
        <div className="grid gap-2 sm:grid-cols-2">
          {STAGES.map(({ value, icon: Icon }) => (
            <button key={value} type="button" onClick={() => set('stage', value)}
                    className={`flex items-center gap-3 rounded-lg border px-4 py-3 text-left text-sm font-medium transition ${
                      form.stage === value
                        ? 'border-primary bg-primary/5 text-primary'
                        : 'border-border bg-card text-foreground hover:border-primary/40'
                    }`}>
              <Icon size={17} className="shrink-0" />
              {t(`onboarding.stage_${value}`)}
            </button>
          ))}
        </div>
      </div>
      <div>
        <label className="label" htmlFor="biz-cat">{t('onboarding.category')}</label>
        <select id="biz-cat" className="input" value={form.category_id ?? ''}
                onChange={(e) => set('category_id', e.target.value ? Number(e.target.value) : null)}>
          <option value="">—</option>
          {(cats || []).map((c: { id: number; name: string }) => (
            <option key={c.id} value={c.id}>{c.name}</option>
          ))}
        </select>
      </div>
    </div>,

    // Step 1: location
    <div key="s1" className="space-y-4">
      <div className="grid gap-3 sm:grid-cols-2">
        <div>
          <label className="label" htmlFor="biz-state">{t('onboarding.state')}</label>
          <input id="biz-state" className="input" value={form.state} onChange={(e) => set('state', e.target.value)} />
        </div>
        <div>
          <label className="label" htmlFor="biz-district">{t('onboarding.district')}</label>
          <input id="biz-district" className="input" value={form.district} onChange={(e) => set('district', e.target.value)} />
        </div>
        <div>
          <label className="label" htmlFor="biz-block">{t('onboarding.block')}</label>
          <input id="biz-block" className="input" value={form.block} onChange={(e) => set('block', e.target.value)} />
        </div>
        <div>
          <label className="label" htmlFor="biz-village">{t('onboarding.village')}</label>
          <input id="biz-village" className="input" value={form.village} onChange={(e) => set('village', e.target.value)} />
        </div>
      </div>
      <div>
        <label className="label">{t('onboarding.map_pin')}</label>
        <MapPicker
          height={260}
          lat={form.latitude}
          lon={form.longitude}
          showLocateMe={false}
          onPick={(lat, lon) => setForm((f) => ({ ...f, latitude: lat, longitude: lon }))}
        />
        {form.latitude != null && form.longitude != null && (
          <p className="mt-1.5 text-xs font-medium text-success">✓ {t('onboarding.map_pin_set')}</p>
        )}
      </div>
      <p className="text-sm text-muted-foreground">{t('onboarding.map_note')}</p>
    </div>,

    // Step 2: products
    <div key="s2" className="space-y-4">
      <div>
        <label className="label" htmlFor="biz-products">{t('onboarding.products')}</label>
        <textarea id="biz-products" className="input" rows={3} value={form.products_services}
                  onChange={(e) => set('products_services', e.target.value)}
                  placeholder={t('onboarding.products_ph')} />
      </div>
      <div>
        <label className="label">
          {t('onboarding.problems')} <span className="text-muted-foreground">({t('onboarding.optional')})</span>
        </label>
        <textarea className="input" rows={2} value={form.current_problems}
                  onChange={(e) => set('current_problems', e.target.value)} />
      </div>
      <div>
        <label className="label">
          {t('onboarding.goals')} <span className="text-muted-foreground">({t('onboarding.optional')})</span>
        </label>
        <textarea className="input" rows={2} value={form.goals}
                  onChange={(e) => set('goals', e.target.value)} />
      </div>
    </div>,

    // Step 3: money numbers
    <div key="s3" className="space-y-4">
      <div className="grid gap-3 sm:grid-cols-2">
        <div>
          <label className="label" htmlFor="biz-inv">{t('onboarding.investment')}</label>
          <input id="biz-inv" className="input" type="number" min={0} inputMode="numeric"
                 value={form.investment_available}
                 onChange={(e) => set('investment_available', e.target.value)} />
        </div>
        <div>
          <label className="label" htmlFor="biz-sales">{t('onboarding.monthly_sales')}</label>
          <input id="biz-sales" className="input" type="number" min={0} inputMode="numeric" value={form.monthly_sales}
                 onChange={(e) => set('monthly_sales', e.target.value)} />
        </div>
        <div>
          <label className="label" htmlFor="biz-exp">{t('onboarding.monthly_expenses')}</label>
          <input id="biz-exp" className="input" type="number" min={0} inputMode="numeric" value={form.monthly_expenses}
                 onChange={(e) => set('monthly_expenses', e.target.value)} />
        </div>
        <div>
          <label className="label" htmlFor="biz-fund">{t('onboarding.funding')}</label>
          <input id="biz-fund" className="input" type="number" min={0} inputMode="numeric"
                 value={form.funding_requirement}
                 onChange={(e) => set('funding_requirement', e.target.value)} />
        </div>
      </div>
      <div className="grid grid-cols-2 gap-3">
        <div>
          <label className="label" htmlFor="biz-cust">{t('onboarding.customers')}</label>
          <input id="biz-cust" className="input" type="number" min={0} inputMode="numeric"
                 value={form.customers_per_month}
                 onChange={(e) => set('customers_per_month', e.target.value)} />
        </div>
        <div>
          <label className="label" htmlFor="biz-emp">{t('onboarding.employees')}</label>
          <input id="biz-emp" className="input" type="number" min={0} inputMode="numeric" value={form.employees}
                 onChange={(e) => set('employees', e.target.value)} />
        </div>
      </div>
    </div>,
  ]

  const LAST = steps.length - 1
  const stepNames = ['step_basic', 'step_location', 'step_products', 'step_money']

  return (
    <div className="mx-auto max-w-2xl">
      <div className="mb-1 flex items-center gap-2">
        <Building2 size={22} className="text-primary" />
        <h1>{isNew ? t('onboarding.add_new_title') : editId ? t('onboarding.edit_title') : t('onboarding.title')}</h1>
      </div>
      <p className="text-sm text-muted-foreground">
        {t('onboarding.step', { n: step + 1, total: LAST + 1 })} · {t(`onboarding.${stepNames[step]}`)}
      </p>

      {/* progress */}
      <div className="mb-5 mt-3 flex gap-1.5">
        {steps.map((_, i) => (
          <div key={i} className={`h-1.5 flex-1 rounded-full ${i <= step ? 'bg-primary' : 'bg-muted'}`} />
        ))}
      </div>

      {error && <div className="mb-3 rounded-lg border border-destructive/25 bg-destructive/10 px-3 py-2 text-sm text-destructive">{error}</div>}

      <div className="card">{steps[step]}</div>

      <div className="mt-4 flex gap-3">
        {step > 0 && (
          <button className="btn-secondary flex-1" onClick={() => setStep(step - 1)}>
            {t('onboarding.back')}
          </button>
        )}
        {step < LAST ? (
          <button className="btn-primary flex-1" onClick={() => setStep(step + 1)}>
            {t('onboarding.next')}
          </button>
        ) : (
          <button className="btn-primary flex-1" onClick={save} disabled={saving}>
            {saving ? <Spinner size={18} /> : (isNew || editId) ? t('onboarding.finish') : t('onboarding.finish')}
          </button>
        )}
      </div>
    </div>
  )
}
