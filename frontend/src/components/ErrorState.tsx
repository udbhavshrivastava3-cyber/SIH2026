import { useTranslation } from 'react-i18next'

export function ErrorState({ message, onRetry }: { message?: string; onRetry?: () => void }) {
  const { t } = useTranslation()
  return (
    <div className="card text-center py-10">
      <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-destructive/10 text-3xl">
        😕
      </div>
      <p className="mx-auto max-w-sm text-sm font-medium text-muted-foreground">{message || t('common.error')}</p>
      {onRetry && (
        <div className="mt-5">
          <button className="btn-secondary mx-auto" onClick={onRetry}>
            {t('common.retry')}
          </button>
        </div>
      )}
    </div>
  )
}

export function EmptyState({ icon = '📭', message }: { icon?: string; message: string }) {
  return (
    <div className="card text-center py-10">
      <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-primary-500/10 text-3xl">
        {icon}
      </div>
      <p className="mx-auto max-w-sm text-sm font-medium text-muted-foreground">{message}</p>
    </div>
  )
}
