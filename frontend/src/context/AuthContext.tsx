import type { ReactNode } from 'react'
import { createContext, useContext, useEffect, useState } from 'react'

interface AuthState {
  token: string | null
  role: string | null
  fullName: string | null
  email: string | null
  login: (token: string, role: string, fullName: string, email: string) => void
  logout: () => void
}

const AuthContext = createContext<AuthState>({
  token: null,
  role: null,
  fullName: null,
  email: null,
  login: () => {},
  logout: () => {},
})

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(() => localStorage.getItem('gum_token'))
  const [role, setRole] = useState<string | null>(() => localStorage.getItem('gum_role'))
  const [fullName, setFullName] = useState<string | null>(() => localStorage.getItem('gum_name'))
  const [email, setEmail] = useState<string | null>(() => localStorage.getItem('gum_email'))

  const login = (t: string, r: string, n: string, e: string) => {
    localStorage.setItem('gum_token', t)
    localStorage.setItem('gum_role', r)
    localStorage.setItem('gum_name', n)
    localStorage.setItem('gum_email', e)
    setToken(t)
    setRole(r)
    setFullName(n)
    setEmail(e)
  }

  const logout = () => {
    localStorage.removeItem('gum_token')
    localStorage.removeItem('gum_role')
    localStorage.removeItem('gum_name')
    localStorage.removeItem('gum_email')
    setToken(null)
    setRole(null)
    setFullName(null)
    setEmail(null)
  }

  useEffect(() => {
    // validate token presence on mount (401 interceptor handles expiry)
  }, [token])

  return (
    <AuthContext.Provider value={{ token, role, fullName, email, login, logout }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  return useContext(AuthContext)
}
