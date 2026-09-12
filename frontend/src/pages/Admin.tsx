import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { api } from '../api/client'
import { LoadingCard } from '../components/Spinner'
import { ErrorState } from '../components/ErrorState'

export default function Admin() {
  const { t } = useTranslation()

  const { data: overview } = useQuery({
    queryKey: ['admin-overview'],
    queryFn: async () => (await api.get('/admin/overview')).data,
  })

  const { data: users } = useQuery({
    queryKey: ['admin-users'],
    queryFn: async () => (await api.get('/admin/users')).data,
  })

  const { data: usage } = useQuery({
    queryKey: ['admin-usage'],
    queryFn: async () => (await api.get('/admin/ai-usage')).data,
  })

  const { data: health } = useQuery({
    queryKey: ['admin-health'],
    queryFn: async () => (await api.get('/admin/system-health')).data,
  })

  if (!overview) return <LoadingCard />

  return (
    <div className="max-w-3xl mx-auto space-y-5">
      <h1 className="text-xl font-bold">{t('admin.title')}</h1>

      {/* Overview counts */}
      <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
        {[
          [t('admin.users'), overview.users],
          [t('admin.businesses'), overview.businesses],
          ['Conversations', overview.conversations],
          ['Messages', overview.messages],
          ['Schemes', overview.schemes],
          ['Documents', overview.documents],
        ].map(([label, value]) => (
          <div key={String(label)} className="card text-center">
            <div className="text-2xl font-extrabold text-primary-700">{String(value)}</div>
            <div className="text-xs text-muted-foreground">{String(label)}</div>
          </div>
        ))}
      </div>

      {/* System health */}
      {health && (
        <div className="card">
          <h2 className="font-semibold mb-2">{t('admin.system_health')}</h2>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-2 text-sm">
            <div className="rounded-xl bg-muted/60 px-3 py-2">
              Database: <b className={health.database === 'ok' ? 'text-green-600' : 'text-red-600'}>{health.database}</b>
            </div>
            <div className="rounded-xl bg-muted/60 px-3 py-2">LLM: <b>{health.llm_provider}</b></div>
            <div className="rounded-xl bg-muted/60 px-3 py-2">Env: <b>{health.env}</b></div>
          </div>
        </div>
      )}

      {/* AI usage */}
      {usage && (
        <div className="card">
          <h2 className="font-semibold mb-2">{t('admin.ai_usage')}</h2>
          <div className="flex gap-4 text-sm mb-3">
            <div>{t('admin.total_calls')}: <b>{usage.total_calls}</b></div>
            <div>{t('admin.failures')}: <b className={usage.failures > 0 ? 'text-red-600' : ''}>{usage.failures}</b></div>
          </div>
          {usage.by_purpose?.length > 0 && (
            <div className="flex flex-wrap gap-1.5 mb-3">
              {usage.by_purpose.map((p: { purpose: string; count: number }) => (
                <span key={p.purpose} className="chip bg-muted text-foreground">{p.purpose}: {p.count}</span>
              ))}
            </div>
          )}
          <div className="overflow-x-auto max-h-60 overflow-y-auto">
            <table className="w-full text-xs">
              <thead className="text-stone-400 border-b">
                <tr><th className="text-left py-1">Provider</th><th>Purpose</th><th>Status</th><th>ms</th></tr>
              </thead>
              <tbody>
                {usage.recent?.map((r: { id: number; provider: string; purpose: string; success: boolean; latency_ms: number }) => (
                  <tr key={r.id} className="border-b border-stone-50">
                    <td className="py-1">{r.provider}</td>
                    <td className="text-center">{r.purpose}</td>
                    <td className={`text-center ${r.success ? 'text-green-600' : 'text-red-600'}`}>{r.success ? 'OK' : 'FAIL'}</td>
                    <td className="text-center">{r.latency_ms}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Users */}
      {users && (
        <div className="card">
          <h2 className="font-semibold mb-2">{t('admin.users')}</h2>
          <div className="overflow-x-auto max-h-72 overflow-y-auto">
            <table className="w-full text-xs">
              <thead className="text-stone-400 border-b">
                <tr><th className="text-left py-1">Name</th><th>Email</th><th>Role</th><th>Businesses</th></tr>
              </thead>
              <tbody>
                {users.map((u: { id: number; full_name: string; email: string; role: string; businesses: number }) => (
                  <tr key={u.id} className="border-b border-stone-50">
                    <td className="py-1.5">{u.full_name}</td>
                    <td>{u.email}</td>
                    <td className="text-center">{u.role}</td>
                    <td className="text-center">{u.businesses}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  )
}
