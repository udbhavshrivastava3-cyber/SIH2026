import { useNavigate } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { Building2, Check, ChevronsUpDown, Plus } from 'lucide-react'
import { Dropdown, MenuItem, MenuDivider } from './dropdown'
import { useBusiness } from '../context/BusinessContext'

export default function BusinessSwitcher({ compact = false }: { compact?: boolean }) {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const { businesses, business, selectBusiness } = useBusiness()

  return (
    <Dropdown
      align="left"
      panelClass="w-72"
      ariaLabel={t('header.business_switcher')}
      trigger={() => (
        <div
          className={`flex max-w-[15rem] items-center gap-2.5 rounded-lg border bg-card px-3 py-2 transition-colors hover:border-primary/40 ${
            compact ? 'py-1.5' : ''
          }`}
        >
          <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-md bg-primary/10 text-primary">
            <Building2 size={15} />
          </div>
          <div className="min-w-0 text-left">
            <div className="truncate text-sm font-semibold leading-tight">
              {business ? business.name : t('header.no_business_yet')}
            </div>
            {!compact && business?.category_name && (
              <div className="truncate text-[11px] text-muted-foreground">{business.category_name}</div>
            )}
          </div>
          <ChevronsUpDown size={14} className="ml-1 shrink-0 text-muted-foreground" />
        </div>
      )}
    >
      {(close) => (
        <>
          <div className="px-3.5 pb-1 pt-1 text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">
            {t('header.business_switcher')}
          </div>
          {businesses.length === 0 && (
            <div className="px-3.5 py-2 text-sm text-muted-foreground">{t('header.no_business_yet')}</div>
          )}
          {businesses.map((b) => (
            <MenuItem
              key={b.id}
              active={business?.id === b.id}
              onClick={() => {
                selectBusiness(b.id)
                close()
              }}
            >
              <span className="flex-1 truncate">{b.name}</span>
              {b.is_demo && <span className="chip bg-saffron-500/15 text-saffron-600 dark:text-saffron-400">{t('common.demo_badge')}</span>}
              {business?.id === b.id && <Check size={15} className="text-primary" />}
            </MenuItem>
          ))}
          <MenuDivider />
          <MenuItem
            onClick={() => {
              close()
              navigate('/onboarding?new=1')
            }}
          >
            <Plus size={16} className="text-primary" />
            {t('header.add_business')}
          </MenuItem>
        </>
      )}
    </Dropdown>
  )
}
