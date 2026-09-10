import { useTranslation } from 'react-i18next'

export function ErrorState({ message, onRetry }: { message?: string; onRetry?: () => void }) {
  const { t } = useTranslation()
  return (
    <div className="card text-center py-8">
      <div className="text-4xl mb-3">😕</div>
      <p className="text-stone-600 mb-4">{message || t('common.error')}</p>
      {onRetry && (
        <button className="btn-secondary mx-auto" onClick={onRetry}>
          {t('common.retry')}
        </button>
      )}
    </div>
  )
}

export function EmptyState({ icon = '📭', message }: { icon?: string; message: string }) {
  return (
    <div className="card text-center py-8">
      <div className="text-4xl mb-3">{icon}</div>
      <p className="text-stone-600">{message}</p>
    </div>
  )
}
