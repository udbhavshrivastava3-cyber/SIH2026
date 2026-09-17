import type { ReactNode } from 'react'
import { createContext, useContext } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../api/client'

export interface BusinessSummary {
  id: number
  name: string
  stage: string
  category_name: string | null
  state: string | null
  district: string | null
  village: string | null
  is_demo: boolean
}

interface BusinessContextValue {
  /** All businesses owned by the user. */
  businesses: BusinessSummary[]
  /** Currently selected business (null when none exists yet). */
  business: BusinessSummary | null
  /** Stable query-key id: 0 when no business is selected. */
  bizId: number
  isLoading: boolean
  /** Select a business (persists) or clear the selection after deletion. */
  selectBusiness: (id: number | null) => void
  /** Invalidate every business-scoped query after data changes. */
  refreshAll: () => void
}

const BusinessContext = createContext<BusinessContextValue>({
  businesses: [],
  business: null,
  bizId: 0,
  isLoading: true,
  selectBusiness: () => {},
  refreshAll: () => {},
})

const STORAGE_KEY = 'gum_biz_id'

export function BusinessProvider({ children }: { children: ReactNode }) {
  const qc = useQueryClient()

  const { data, isLoading } = useQuery({
    queryKey: ['businesses'],
    queryFn: async () => (await api.get('/business/list')).data as BusinessSummary[],
  })

  const businesses = data ?? []

  const stored = Number(localStorage.getItem(STORAGE_KEY) || 0)
  const business =
    businesses.find((b) => b.id === stored) ??
    businesses[0] ??
    null

  const bizId = business?.id ?? 0

  const selectBusiness = (id: number | null) => {
    if (id == null) localStorage.removeItem(STORAGE_KEY)
    else localStorage.setItem(STORAGE_KEY, String(id))
    // Refetch everything that depends on the selected business.
    qc.invalidateQueries()
  }

  const refreshAll = () => qc.invalidateQueries()

  return (
    <BusinessContext.Provider
      value={{ businesses, business, bizId, isLoading, selectBusiness, refreshAll }}
    >
      {children}
    </BusinessContext.Provider>
  )
}

export function useBusiness() {
  return useContext(BusinessContext)
}
