import axios from 'axios'

export const api = axios.create({
  baseURL: '/api/v1',
  timeout: 90000,
})

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('gum_token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

api.interceptors.response.use(
  (r) => r,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem('gum_token')
      if (!window.location.pathname.includes('/login')) {
        window.location.href = '/login'
      }
    }
    return Promise.reject(error)
  },
)

/** Friendly error message — never expose raw backend exceptions to users. */
export function friendlyError(err: unknown): string {
  const e = err as { response?: { data?: { detail?: string }; status?: number }; code?: string }
  if (e.code === 'ECONNABORTED') return 'The request took too long. Please try again.'
  if (!e.response) return 'Cannot reach the server. Check your connection.'
  const status = e.response.status ?? 0
  if (status === 401) return 'Please login again.'
  if (status === 403) return 'You do not have permission for this.'
  if (status === 404) return 'Not found.'
  if (status === 422) return 'Please check the values you entered.'
  if (status >= 500) return "We couldn't complete the analysis right now. Please try again."
  return e.response.data?.detail || 'Something went wrong. Please try again.'
}
