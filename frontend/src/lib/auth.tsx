import { createContext, useCallback, useContext, useEffect, useState, ReactNode } from 'react'
import { api, tokens } from './api'

export type User = { id: number; email: string; full_name: string; first_name: string; last_name: string; role: 'student' | 'teacher' | 'university_admin' | 'super_admin' }
type Ctx = { user: User | null; loading: boolean; login: (e: string, p: string) => Promise<User>; register: (d: any) => Promise<User>; logout: () => Promise<void>; refreshUser: () => Promise<void> }
const AuthCtx = createContext<Ctx>(null as any)
export const useAuth = () => useContext(AuthCtx)

const USER_KEY = 'edumind:user'
const readUser = (): User | null => { try { const raw = localStorage.getItem(USER_KEY); return raw ? (JSON.parse(raw) as User) : null } catch { return null } }
const saveUser = (u: User | null) => { try { if (u) localStorage.setItem(USER_KEY, JSON.stringify(u)); else localStorage.removeItem(USER_KEY) } catch { /* storage full or blocked */ } }

export function AuthProvider({ children }: { children: ReactNode }) {
  // The last known user is cached so the installed app can open with its shell while offline.
  const [user, setUser] = useState<User | null>(() => (tokens.access ? readUser() : null))
  const [loading, setLoading] = useState(!!tokens.access)
  const apply = (u: User | null) => { setUser(u); saveUser(u) }
  const refreshUser = useCallback(async () => { const r = await api.get('/auth/me/'); setUser(r.data); saveUser(r.data) }, [])
  useEffect(() => {
    if (tokens.access) refreshUser().catch((e: any) => { if (e?.response?.status === 401) { tokens.clear(); apply(null) } }).finally(() => setLoading(false))
    const out = () => { tokens.clear(); apply(null) }
    window.addEventListener('edumind:logout', out)
    return () => window.removeEventListener('edumind:logout', out)
  }, [refreshUser])
  const finish = (r: any) => { tokens.set(r.data.access, r.data.refresh); apply(r.data.user); return r.data.user as User }
  const login = async (email: string, password: string) => finish(await api.post('/auth/login/', { email, password }))
  const register = async (d: any) => finish(await api.post('/auth/register/', d))
  const logout = async () => { try { await api.post('/auth/logout/', { refresh: tokens.refresh }) } catch { /* ignore */ } tokens.clear(); apply(null) }
  return <AuthCtx.Provider value={{ user, loading, login, register, logout, refreshUser }}>{children}</AuthCtx.Provider>
}

export const homeFor = (role: User['role']) => ({ student: '/app', teacher: '/teacher', university_admin: '/admin', super_admin: '/admin' }[role])
