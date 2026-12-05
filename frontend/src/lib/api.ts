import axios, { AxiosError } from 'axios'

export const api = axios.create({ baseURL: '/api' })

const ACCESS = 'edumind_access'
const REFRESH = 'edumind_refresh'
export const tokens = {
  get access() { return localStorage.getItem(ACCESS) },
  get refresh() { return localStorage.getItem(REFRESH) },
  set(a: string, r?: string) { localStorage.setItem(ACCESS, a); if (r) localStorage.setItem(REFRESH, r) },
  clear() { localStorage.removeItem(ACCESS); localStorage.removeItem(REFRESH) },
}

api.interceptors.request.use((cfg) => {
  if (tokens.access) cfg.headers.Authorization = `Bearer ${tokens.access}`
  return cfg
})

let refreshing: Promise<string | null> | null = null
async function refreshAccess(): Promise<string | null> {
  if (!tokens.refresh) return null
  try {
    const r = await axios.post('/api/auth/refresh/', { refresh: tokens.refresh })
    tokens.set(r.data.access, r.data.refresh)
    return r.data.access
  } catch { tokens.clear(); return null }
}

// A request that never reached the server means the device is offline: tell the UI.
let netDown = false
const setNet = (down: boolean) => {
  if (netDown === down) return
  netDown = down
  window.dispatchEvent(new Event(down ? 'edumind:net-down' : 'edumind:net-up'))
}

api.interceptors.response.use((r) => { setNet(false); return r }, async (err: AxiosError) => {
  if (!err.response) setNet(true)
  const cfg: any = err.config
  if (err.response?.status === 401 && cfg && !cfg._retry && !cfg.url?.includes('/auth/')) {
    cfg._retry = true
    refreshing = refreshing ?? refreshAccess().finally(() => { refreshing = null })
    const t = await refreshing
    if (t) { cfg.headers.Authorization = `Bearer ${t}`; return api(cfg) }
    window.dispatchEvent(new Event('edumind:logout'))
  }
  return Promise.reject(err)
})

/** Turn any API error into a readable message. */
export function errMsg(e: any): string {
  if (e && !e.response) return 'You are offline. Reconnect and try again.'
  const d = e?.response?.data
  if (!d) return e?.message || 'Something went wrong'
  if (typeof d === 'string') return d.slice(0, 200)
  if (d.detail) return String(d.detail)
  const first = Object.entries(d)[0]
  if (first) return `${first[0]}: ${Array.isArray(first[1]) ? (first[1] as any[]).join(' ') : first[1]}`
  return 'Request failed'
}
export const results = (d: any): any[] => (Array.isArray(d) ? d : d?.results ?? [])
