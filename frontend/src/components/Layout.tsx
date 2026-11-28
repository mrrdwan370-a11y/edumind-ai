import { useEffect, useState } from 'react'
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom'
import { useAuth } from '../lib/auth'
import { api } from '../lib/api'

export function useTheme() {
  const [dark, setDark] = useState(() => localStorage.getItem('theme') === 'dark' || (!localStorage.getItem('theme') && matchMedia('(prefers-color-scheme: dark)').matches))
  useEffect(() => { document.documentElement.classList.toggle('dark', dark); localStorage.setItem('theme', dark ? 'dark' : 'light') }, [dark])
  return { dark, toggle: () => setDark((d) => !d) }
}
const ThemeBtn = () => { const { dark, toggle } = useTheme(); return <button className="btn-ghost" onClick={toggle} aria-label="Toggle dark mode">{dark ? 'Light' : 'Dark'}</button> }
const Logo = () => <Link to="/" className="flex items-center gap-2 text-lg font-bold"><span className="grid h-8 w-8 place-items-center rounded-lg bg-brand-600 text-white">E</span>EduMind AI</Link>

export function PublicLayout() {
  const { user } = useAuth()
  const link = ({ isActive }: any) => `text-sm ${isActive ? 'font-semibold text-brand-600' : 'text-slate-600 dark:text-slate-300'}`
  return <div className="min-h-screen">
    <header className="border-b border-slate-200 bg-white/80 backdrop-blur dark:border-slate-800 dark:bg-slate-900/80">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-3">
        <Logo />
        <nav className="flex flex-wrap items-center gap-4"><NavLink to="/features" className={link}>Features</NavLink><NavLink to="/pricing" className={link}>Pricing</NavLink><NavLink to="/about" className={link}>About</NavLink><NavLink to="/contact" className={link}>Contact</NavLink></nav>
        <div className="flex items-center gap-2"><ThemeBtn />{user ? <Link to="/app" className="btn-primary">Open app</Link> : <><Link to="/login" className="btn-ghost">Log in</Link><Link to="/register" className="btn-primary">Get started</Link></>}</div>
      </div>
    </header>
    <main className="mx-auto max-w-6xl px-4 py-10"><Outlet /></main>
    <footer className="border-t border-slate-200 py-6 text-center text-sm text-slate-500 dark:border-slate-800">EduMind AI. Adaptive learning intelligence.</footer>
  </div>
}

type NavItem = [string, string]
const NAV: Record<string, NavItem[]> = {
  student: [['/app', 'Dashboard'], ['/app/courses', 'My Courses'], ['/app/tutor', 'AI Tutor'], ['/app/quizzes', 'Quiz Center'], ['/app/path', 'Learning Path'], ['/app/knowledge', 'Knowledge Profile'], ['/app/revision', 'Revision'], ['/app/analytics', 'Analytics'], ['/app/settings', 'Settings']],
  teacher: [['/teacher', 'Dashboard'], ['/teacher/courses', 'Courses'], ['/teacher/upload', 'Content Upload'], ['/teacher/quizzes', 'Quiz Builder'], ['/teacher/students', 'Student Analytics'], ['/teacher/settings', 'Settings']],
  admin: [['/admin', 'Dashboard'], ['/admin/users', 'Users'], ['/admin/universities', 'Universities'], ['/admin/courses', 'Courses'], ['/admin/subscriptions', 'Subscriptions'], ['/admin/ai-usage', 'AI Usage'], ['/admin/reports', 'Reports'], ['/admin/system', 'System Settings']],
}
export function AppLayout({ area }: { area: 'student' | 'teacher' | 'admin' }) {
  const { user, logout } = useAuth(); const nav = useNavigate(); const [open, setOpen] = useState(false); const [unread, setUnread] = useState(0)
  useEffect(() => { if (area === 'student') api.get('/notifications/unread_count/').then((r) => setUnread(r.data.count)).catch(() => {}) }, [area])
  const items = NAV[area].filter(([to]) => !(user?.role === 'university_admin' && ['/admin/universities', '/admin/ai-usage', '/admin/system', '/admin/subscriptions'].includes(to)))
  return <div className="min-h-screen md:flex">
    <aside className={`${open ? 'block' : 'hidden'} w-full shrink-0 border-r border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900 md:block md:w-60`}>
      <div className="mb-4 hidden md:block"><Logo /></div>
      <nav className="space-y-1" aria-label="Main">{items.map(([to, label]) => <NavLink key={to} to={to} end={to.split('/').length <= 2} onClick={() => setOpen(false)}
        className={({ isActive }) => `flex items-center justify-between rounded-lg px-3 py-2 text-sm ${isActive ? 'bg-brand-50 font-semibold text-brand-700 dark:bg-indigo-950 dark:text-indigo-200' : 'hover:bg-slate-100 dark:hover:bg-slate-800'}`}>{label}{label === 'Revision' && unread > 0 && <span className="badge bg-red-600 text-white">{unread}</span>}</NavLink>)}</nav>
    </aside>
    <div className="flex-1">
      <header className="flex items-center justify-between border-b border-slate-200 bg-white px-4 py-3 dark:border-slate-800 dark:bg-slate-900">
        <button className="btn-ghost md:hidden" onClick={() => setOpen(!open)} aria-label="Menu">Menu</button>
        <div className="hidden text-sm text-slate-500 md:block">{user?.full_name} <span className="badge bg-slate-100 dark:bg-slate-800">{user?.role.replace('_', ' ')}</span></div>
        <div className="flex gap-2"><ThemeBtn /><button className="btn-ghost" onClick={async () => { await logout(); nav('/') }}>Log out</button></div>
      </header>
      <main className="mx-auto max-w-6xl p-4 md:p-6"><Outlet /></main>
    </div>
  </div>
}
