import { ReactNode, useState } from 'react'
import { errMsg } from '../lib/api'

export function Spinner() { return <div role="status" aria-label="Loading" className="mx-auto my-8 h-6 w-6 animate-spin rounded-full border-2 border-brand-500 border-t-transparent" /> }
export function ErrorBox({ children }: { children: ReactNode }) { return children ? <div role="alert" className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700 dark:border-red-900 dark:bg-red-950 dark:text-red-300">{children}</div> : null }
export function Empty({ title, hint, action }: { title: string; hint?: string; action?: ReactNode }) {
  return <div className="card text-center"><p className="font-medium">{title}</p>{hint && <p className="mt-1 text-sm text-slate-500">{hint}</p>}{action && <div className="mt-3">{action}</div>}</div>
}
export function Page({ title, subtitle, actions, children }: { title: string; subtitle?: string; actions?: ReactNode; children: ReactNode }) {
  return <div className="space-y-5"><div className="flex flex-wrap items-end justify-between gap-3"><div><h1 className="text-2xl font-semibold">{title}</h1>{subtitle && <p className="text-sm text-slate-500">{subtitle}</p>}</div>{actions}</div>{children}</div>
}
export function Async({ loading, error, children }: { loading: boolean; error: string; children: ReactNode }) {
  if (loading) return <Spinner />
  if (error) return <ErrorBox>{error}</ErrorBox>
  return <>{children}</>
}
export function Stat({ label, value, hint }: { label: string; value: ReactNode; hint?: string }) {
  return <div className="card"><p className="text-xs uppercase tracking-wide text-slate-500">{label}</p><p className="mt-1 text-2xl font-semibold">{value ?? '-'}</p>{hint && <p className="mt-1 text-xs text-slate-500">{hint}</p>}</div>
}
const tone: Record<string, string> = {
  green: 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300', red: 'bg-red-100 text-red-800 dark:bg-red-950 dark:text-red-300',
  amber: 'bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300', blue: 'bg-brand-100 text-brand-700 dark:bg-indigo-950 dark:text-indigo-300', gray: 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300',
}
export const Badge = ({ children, color = 'gray' }: { children: ReactNode; color?: keyof typeof tone }) => <span className={`badge ${tone[color]}`}>{children}</span>
export const levelColor = (l: string) => ({ mastered: 'green', proficient: 'blue', developing: 'amber', struggling: 'red' } as any)[l] || 'gray'
export const pct = (v: number | null | undefined) => (v == null ? '-' : `${Math.round(v * 100)}%`)
export function Bar({ value, color = 'bg-brand-500' }: { value: number | null; color?: string }) {
  return <div className="h-2 w-full rounded-full bg-slate-200 dark:bg-slate-800" role="progressbar" aria-valuenow={Math.round((value ?? 0) * 100)}><div className={`h-2 rounded-full ${color}`} style={{ width: `${Math.round((value ?? 0) * 100)}%` }} /></div>
}
export function Field({ label, children }: { label: string; children: ReactNode }) { return <label className="block"><span className="label">{label}</span>{children}</label> }

/** Runs an async action with busy and error state. */
export function useAction() {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [ok, setOk] = useState('')
  const run = async <T,>(fn: () => Promise<T>, okMsg = ''): Promise<T | undefined> => {
    setBusy(true); setError(''); setOk('')
    try { const r = await fn(); setOk(okMsg); return r } catch (e) { setError(errMsg(e)) } finally { setBusy(false) }
  }
  return { busy, error, ok, run, setError }
}
