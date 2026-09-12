import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { api, friendlyError } from '../api/client'
import { Spinner } from '../components/Spinner'

interface BusinessForm {
  name: string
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
}

const EMPTY: BusinessForm = {
  name: '', stage: '', category_id: null, state: '', district: '', block: '', village: '',
  products_services: '', investment_available: '', monthly_sales: '', monthly_expenses: '',
  customers_per_month: '', employees: '', current_problems: '', goals: '', funding_requirement: '',
}

const STAGES = ['IDEA', 'STARTING', 'EXISTING', 'EXPANSION', 'STRUGGLING']
const num = (v: number | string) => (v === '' || v == null ? 0 : Number(v))

export default function Onboarding() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const qc = useQueryClient()
  const [step, setStep] = useState(0)
  const [form, setForm] = useState<BusinessForm>(EMPTY)
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)

  const { data: cats } = useQuery({
    queryKey: ['categories'],
    queryFn: async () => (await api.get('/business/categories')).data,
  })

  const { data: existing, isSuccess } = useQuery({
    queryKey: ['my-business'],
    queryFn: async () => (await api.get('/business/me')).data,
  })

  useEffect(() => {
    if (isSuccess && existing && existing.id > 0) {
      setForm({
        name: existing.name || '',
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
      })
    }
  }, [isSuccess, existing?.id])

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
        name: form.name.trim(),
        stage: form.stage,
        category_id: form.category_id,
        investment_available: num(form.investment_available),
        monthly_sales: num(form.monthly_sales),
        monthly_expenses: num(form.monthly_expenses),
        customers_per_month: num(form.customers_per_month),
        employees: num(form.employees),
        funding_requirement: num(form.funding_requirement),
      })
      await qc.invalidateQueries({ queryKey: ['my-business'] })
      navigate('/')
    } catch (err) {
      setError(friendlyError(err))
    } finally {
      setSaving(false)
    }
  }

  const steps = [
    // Step 0: name + stage + category
    <div key="s0" className="space-y-4">
      <div>
        <label className="label">{t('onboarding.name')} *</label>
        <input className="input" value={form.name} onChange={(e) => set('name', e.target.value)}
               placeholder="e.g. Sunita Snacks" />
      </div>
      <div>
        <label className="label">{t('onboarding.stage')} *</label>
        <div className="grid grid-cols-1 gap-2">
          {STAGES.map((s) => (
            <button key={s} type="button" onClick={() => set('stage', s)}
                    className={`rounded-xl border px-4 py-3 text-left text-sm font-medium transition ${
                      form.stage === s
                        ? 'border-primary-500 bg-primary-50 text-primary-700'
                        : 'border-border bg-card text-foreground'
                    }`}>
              {t(`onboarding.stage_${s}`)}
            </button>
          ))}
        </div>
      </div>
      <div>
        <label className="label">{t('onboarding.category')}</label>
        <select className="input" value={form.category_id ?? ''}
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
      <div>
        <label className="label">{t('onboarding.state')}</label>
        <input className="input" value={form.state} onChange={(e) => set('state', e.target.value)} />
      </div>
      <div>
        <label className="label">{t('onboarding.district')}</label>
        <input className="input" value={form.district} onChange={(e) => set('district', e.target.value)} />
      </div>
      <div>
        <label className="label">{t('onboarding.block')}</label>
        <input className="input" value={form.block} onChange={(e) => set('block', e.target.value)} />
      </div>
      <div>
        <label className="label">{t('onboarding.village')}</label>
        <input className="input" value={form.village} onChange={(e) => set('village', e.target.value)} />
      </div>
    </div>,

    // Step 2: products
    <div key="s2" className="space-y-4">
      <div>
        <label className="label">{t('onboarding.products')}</label>
        <textarea className="input" rows={3} value={form.products_services}
                  onChange={(e) => set('products_services', e.target.value)}
                  placeholder={t('onboarding.products_ph')} />
      </div>
      <div>
        <label className="label">
          {t('onboarding.problems')} <span className="text-stone-400">({t('onboarding.optional')})</span>
        </label>
        <textarea className="input" rows={2} value={form.current_problems}
                  onChange={(e) => set('current_problems', e.target.value)} />
      </div>
      <div>
        <label className="label">
          {t('onboarding.goals')} <span className="text-stone-400">({t('onboarding.optional')})</span>
        </label>
        <textarea className="input" rows={2} value={form.goals}
                  onChange={(e) => set('goals', e.target.value)} />
      </div>
    </div>,

    // Step 3: money numbers
    <div key="s3" className="space-y-4">
      <div>
        <label className="label">{t('onboarding.investment')}</label>
        <input className="input" type="number" min={0} inputMode="numeric"
               value={form.investment_available}
               onChange={(e) => set('investment_available', e.target.value)} />
      </div>
      <div>
        <label className="label">{t('onboarding.monthly_sales')}</label>
        <input className="input" type="number" min={0} inputMode="numeric" value={form.monthly_sales}
               onChange={(e) => set('monthly_sales', e.target.value)} />
      </div>
      <div>
        <label className="label">{t('onboarding.monthly_expenses')}</label>
        <input className="input" type="number" min={0} inputMode="numeric" value={form.monthly_expenses}
               onChange={(e) => set('monthly_expenses', e.target.value)} />
      </div>
      <div className="grid grid-cols-2 gap-3">
        <div>
          <label className="label">{t('onboarding.customers')}</label>
          <input className="input" type="number" min={0} inputMode="numeric"
                 value={form.customers_per_month}
                 onChange={(e) => set('customers_per_month', e.target.value)} />
        </div>
        <div>
          <label className="label">{t('onboarding.employees')}</label>
          <input className="input" type="number" min={0} inputMode="numeric" value={form.employees}
                 onChange={(e) => set('employees', e.target.value)} />
        </div>
      </div>
      <div>
        <label className="label">{t('onboarding.funding')}</label>
        <input className="input" type="number" min={0} inputMode="numeric"
               value={form.funding_requirement}
               onChange={(e) => set('funding_requirement', e.target.value)} />
      </div>
    </div>,
  ]

  const LAST = steps.length - 1

  return (
    <div className="max-w-lg mx-auto">
      <h1 className="text-xl font-bold mb-1">{t('onboarding.title')}</h1>
      <p className="text-sm text-muted-foreground mb-4">{t('onboarding.step', { n: step + 1, total: LAST + 1 })}</p>

      {/* progress */}
      <div className="mb-5 flex gap-1.5">
        {steps.map((_, i) => (
          <div key={i} className={`h-1.5 flex-1 rounded-full ${i <= step ? 'bg-primary-500' : 'bg-stone-200'}`} />
        ))}
      </div>

      {error && <div className="mb-3 rounded-xl bg-red-50 px-3 py-2 text-sm text-red-700">{error}</div>}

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
            {saving ? <Spinner size={18} /> : t('onboarding.finish')}
          </button>
        )}
      </div>
    </div>
  )
}
