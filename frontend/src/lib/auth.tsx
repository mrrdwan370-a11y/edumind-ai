import { createContext, useCallback, useContext, useEffect, useState, ReactNode } from 'react'
import { api, tokens } from './api'

export type User = { id: number; email: string; full_name: string; first_name: string; last_name: string; role: 'student' | 'teacher' | 'university_admin' | 'super_admin' }
type Ctx = { user: User | null; loading: boolean; login: (e: string, p: string) => Promise<User>; register: (d: any) => Promise<User>; logout: () => Promise<void>; refreshUser: () => Promise<void> }
const AuthCtx = createContext<Ctx>(null as any)
export const useAuth = () => useContext(AuthCtx)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(!!tokens.access)
  const refreshUser = useCallback(async () => { const r = await api.get('/auth/me/'); setUser(r.data) }, [])
  useEffect(() => {
    if (tokens.access) refreshUser().catch(() => tokens.clear()).finally(() => setLoading(false))
    const out = () => { tokens.clear(); setUser(null) }
    window.addEventListener('edumind:logout', out)
    return () => window.removeEventListener('edumind:logout', out)
  }, [refreshUser])
  const finish = (r: any) => { tokens.set(r.data.access, r.data.refresh); setUser(r.data.user); return r.data.user as User }
  const login = async (email: string, password: string) => finish(await api.post('/auth/login/', { email, password }))
  const register = async (d: any) => finish(await api.post('/auth/register/', d))
  const logout = async () => { try { await api.post('/auth/logout/', { refresh: tokens.refresh }) } catch { /* ignore */ } tokens.clear(); setUser(null) }
  return <AuthCtx.Provider value={{ user, loading, login, register, logout, refreshUser }}>{children}</AuthCtx.Provider>
}

export const homeFor = (role: User['role']) => ({ student: '/app', teacher: '/teacher', university_admin: '/admin', super_admin: '/admin' }[role])
