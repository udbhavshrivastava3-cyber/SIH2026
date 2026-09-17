import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { Bell, AlertTriangle, CheckCircle2 } from 'lucide-react'
import { Dropdown, MenuDivider, MenuItem } from './dropdown'
import { api } from '../api/client'
import { useBusiness } from '../context/BusinessContext'

interface Notice {
  icon: 'warn' | 'ok'
  text: string
}

/** Notifications are derived from the user's REAL data — nothing fabricated. */
export default function NotificationMenu() {
  const { t } = useTranslation()
  const { bizId } = useBusiness()

  const { data: fin } = useQuery({
    queryKey: ['financials-latest', bizId],
    queryFn: async () => (await api.get(`/business/${bizId}/financials/latest`)).data,
    enabled: bizId > 0,
  })
  const { data: risks } = useQuery({
    queryKey: ['risks', bizId],
    queryFn: async () => (await api.get(`/business/${bizId}/risks`)).data,
    enabled: bizId > 0,
  })

  const notices: Notice[] = []
  const proj = fin?.projection
  if (proj?.net_profit < 0) {
    notices.push({ icon: 'warn', text: `${t('financials.net_profit')}: ${proj.net_profit}` })
  }
  const highRisks = (risks?.risks || []).filter((r: { severity: string }) => r.severity === 'HIGH')
  if (highRisks.length > 0) {
    notices.push({ icon: 'warn', text: `${t('dashboard.top_risk')}: ${highRisks[0].title}` })
  }
  if (proj && !notices.length) {
    notices.push({ icon: 'ok', text: t('dashboard.financial_snapshot') })
  }

  const count = notices.filter((n) => n.icon === 'warn').length

  return (
    <Dropdown panelClass="w-80" ariaLabel={t('header.notifications')} trigger={() => (
      <div className="relative flex h-9 w-9 items-center justify-center rounded-lg border bg-card text-muted-foreground transition-colors hover:border-primary/40 hover:text-foreground">
        <Bell size={16} />
        {count > 0 && (
          <span className="absolute -right-1 -top-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-destructive px-1 text-[10px] font-bold text-white">
            {count}
          </span>
        )}
      </div>
    )}>
      {() => (
        <>
          <div className="px-3.5 pb-1 pt-1 text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">
            {t('header.notifications_title')}
          </div>
          {notices.length === 0 && (
            <div className="px-3.5 py-3 text-sm text-muted-foreground">{t('header.no_notifications')}</div>
          )}
          {notices.map((n, i) => (
            <div key={i} className="flex items-start gap-2.5 px-3.5 py-2 text-sm">
              {n.icon === 'warn' ? (
                <AlertTriangle size={16} className="mt-0.5 shrink-0 text-saffron-600 dark:text-saffron-400" />
              ) : (
                <CheckCircle2 size={16} className="mt-0.5 shrink-0 text-success" />
              )}
              <span>{n.text}</span>
            </div>
          ))}
          <MenuDivider />
          <MenuItem onClick={() => { window.location.hash = '' }}>
            <span className="text-xs text-muted-foreground">{t('dashboard.financial_snapshot')}</span>
          </MenuItem>
        </>
      )}
    </Dropdown>
  )
}
