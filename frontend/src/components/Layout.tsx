import { useEffect, useState } from 'react'
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom'
import { useAuth } from '../lib/auth'
import { api } from '../lib/api'
import { InstallBanner, InstallRow, useInstall } from './InstallPrompt'

export function useTheme() {
  const [dark, setDark] = useState(() => localStorage.getItem('theme') === 'dark' || (!localStorage.getItem('theme') && matchMedia('(prefers-color-scheme: dark)').matches))
  useEffect(() => { document.documentElement.classList.toggle('dark', dark); localStorage.setItem('theme', dark ? 'dark' : 'light') }, [dark])
  return { dark, toggle: () => setDark((d) => !d) }
}
const ThemeBtn = () => { const { dark, toggle } = useTheme(); return <button className="btn-ghost tap px-3" onClick={toggle} aria-label="Toggle dark mode">{dark ? 'Light' : 'Dark'}</button> }
const Logo = () => <Link to="/" className="flex items-center gap-2 text-lg font-bold"><span className="grid h-8 w-8 place-items-center rounded-lg bg-brand-600 text-white">E</span>EduMind AI</Link>

const PATHS: Record<string, string> = {
  home: 'M3 10.6 12 3l9 7.6M5.5 9.2V20a1 1 0 0 0 1 1H10v-5.5h4V21h3.5a1 1 0 0 0 1-1V9.2',
  book: 'M4 5.2A2.2 2.2 0 0 1 6.2 3H20v14.5H6.2A2.2 2.2 0 0 0 4 19.7zM4 19.7A2.2 2.2 0 0 1 6.2 17.5H20',
  tutor: 'M12 3.5v2.2M12 18.3v2.2M4.5 12h2.2M17.3 12h2.2M12 8.2a3.8 3.8 0 1 0 0 7.6 3.8 3.8 0 0 0 0-7.6z',
  quiz: 'M8.5 3.5h7l2 2.5V20a.5.5 0 0 1-.5.5h-10a.5.5 0 0 1-.5-.5V3.5zM9 12l2 2 4-4',
  chart: 'M4.5 20V10.5M10 20V4.5M15.5 20v-6.5M21 20V8',
  upload: 'M12 16.5V4.5M8 8.5 12 4.5l4 4M4.5 16.5v2.5a1 1 0 0 0 1 1h13a1 1 0 0 0 1-1v-2.5',
  users: 'M8.5 11a3.2 3.2 0 1 0 0-6.4 3.2 3.2 0 0 0 0 6.4zM3.5 20c0-2.8 2.2-5 5-5s5 2.2 5 5M16 5.2a3 3 0 0 1 0 5.8M17.5 15.3c1.9.6 3.2 2.4 3.2 4.7',
  card: 'M3.5 7.5h17v10a1 1 0 0 1-1 1h-15a1 1 0 0 1-1-1zM3.5 11h17M7 15h3',
  settings: 'M12 15.2a3.2 3.2 0 1 0 0-6.4 3.2 3.2 0 0 0 0 6.4zM19.4 14.6a1.4 1.4 0 0 0 .3 1.5l.1.1a1.7 1.7 0 1 1-2.4 2.4l-.1-.1a1.4 1.4 0 0 0-2.4 1v.2a1.7 1.7 0 1 1-3.4 0v-.1a1.4 1.4 0 0 0-2.4-1l-.1.1a1.7 1.7 0 1 1-2.4-2.4l.1-.1a1.4 1.4 0 0 0-1-2.4h-.2a1.7 1.7 0 1 1 0-3.4h.1a1.4 1.4 0 0 0 1-2.4l-.1-.1a1.7 1.7 0 1 1 2.4-2.4l.1.1a1.4 1.4 0 0 0 2.4-1v-.2a1.7 1.7 0 1 1 3.4 0v.1a1.4 1.4 0 0 0 2.4 1l.1-.1a1.7 1.7 0 1 1 2.4 2.4l-.1.1a1.4 1.4 0 0 0 1 2.4h.2a1.7 1.7 0 1 1 0 3.4h-.1a1.4 1.4 0 0 0-1.3.9z',
  more: 'M5.5 12h.01M12 12h.01M18.5 12h.01',
}
const Icon = ({ name, className = 'h-5 w-5' }: { name: string; className?: string }) => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" className={className} aria-hidden="true"><path d={PATHS[name] || PATHS.home} /></svg>
)

function OfflineBanner() {
  const [offline, setOffline] = useState(typeof navigator !== 'undefined' && navigator.onLine === false)
  useEffect(() => {
    const on = () => setOffline(false); const off = () => setOffline(true)
    window.addEventListener('online', on); window.addEventListener('offline', off)
    window.addEventListener('edumind:net-up', on); window.addEventListener('edumind:net-down', off)
    return () => {
      window.removeEventListener('online', on); window.removeEventListener('offline', off)
      window.removeEventListener('edumind:net-up', on); window.removeEventListener('edumind:net-down', off)
    }
  }, [])
  if (!offline) return null
  return <div className="bg-amber-500 px-4 py-1.5 text-center text-xs font-medium text-white">You are offline. Showing what was already loaded.</div>
}

export function PublicLayout() {
  const { user } = useAuth()
  const link = ({ isActive }: any) => `whitespace-nowrap text-sm ${isActive ? 'font-semibold text-brand-600' : 'text-slate-600 dark:text-slate-300'}`
  return <div className="min-h-screen">
    <header className="safe-t sticky top-0 z-30 border-b border-slate-200 bg-white/90 backdrop-blur dark:border-slate-800 dark:bg-slate-900/90">
      <div className="mx-auto flex max-w-6xl items-center justify-between gap-2 px-4 py-2.5">
        <Logo />
        <nav className="hidden items-center gap-4 sm:flex"><NavLink to="/features" className={link}>Features</NavLink><NavLink to="/pricing" className={link}>Pricing</NavLink><NavLink to="/about" className={link}>About</NavLink><NavLink to="/contact" className={link}>Contact</NavLink></nav>
        <div className="flex items-center gap-2"><span className="hidden sm:block"><ThemeBtn /></span>{user ? <Link to="/app" className="btn-primary">Open app</Link> : <><Link to="/login" className="btn-ghost hidden sm:inline-flex">Log in</Link><Link to="/register" className="btn-primary">Get started</Link></>}</div>
      </div>
      <nav className="flex items-center gap-4 overflow-x-auto border-t border-slate-100 px-4 py-2 sm:hidden dark:border-slate-800"><NavLink to="/features" className={link}>Features</NavLink><NavLink to="/pricing" className={link}>Pricing</NavLink><NavLink to="/about" className={link}>About</NavLink><NavLink to="/contact" className={link}>Contact</NavLink><NavLink to="/login" className={link}>Log in</NavLink></nav>
    </header>
    <OfflineBanner />
    <main className="mx-auto max-w-6xl px-4 py-8 sm:py-10"><Outlet /></main>
    <footer className="border-t border-slate-200 py-6 text-center text-sm text-slate-500 dark:border-slate-800">EduMind AI. Adaptive learning intelligence.</footer>
    <InstallBanner />
  </div>
}

type NavItem = [string, string]
const NAV: Record<string, NavItem[]> = {
  student: [['/app', 'Dashboard'], ['/app/courses', 'My Courses'], ['/app/tutor', 'AI Tutor'], ['/app/quizzes', 'Quiz Center'], ['/app/path', 'Learning Path'], ['/app/knowledge', 'Knowledge Profile'], ['/app/revision', 'Revision'], ['/app/analytics', 'Analytics'], ['/app/settings', 'Settings']],
  teacher: [['/teacher', 'Dashboard'], ['/teacher/courses', 'Courses'], ['/teacher/upload', 'Content Upload'], ['/teacher/quizzes', 'Quiz Builder'], ['/teacher/students', 'Student Analytics'], ['/teacher/settings', 'Settings']],
  admin: [['/admin', 'Dashboard'], ['/admin/users', 'Users'], ['/admin/universities', 'Universities'], ['/admin/courses', 'Courses'], ['/admin/subscriptions', 'Subscriptions'], ['/admin/ai-usage', 'AI Usage'], ['/admin/reports', 'Reports'], ['/admin/system', 'System Settings']],
}
const TABS: Record<string, NavItem[]> = {
  student: [['/app', 'Home'], ['/app/courses', 'Courses'], ['/app/tutor', 'Tutor'], ['/app/quizzes', 'Quizzes']],
  teacher: [['/teacher', 'Home'], ['/teacher/courses', 'Courses'], ['/teacher/upload', 'Upload'], ['/teacher/students', 'Students']],
  admin: [['/admin', 'Home'], ['/admin/users', 'Users'], ['/admin/courses', 'Courses'], ['/admin/reports', 'Reports']],
}
const TAB_ICONS: Record<string, string> = { Home: 'home', Courses: 'book', Tutor: 'tutor', Quizzes: 'quiz', Upload: 'upload', Students: 'users', Users: 'users', Reports: 'chart' }

export function AppLayout({ area }: { area: 'student' | 'teacher' | 'admin' }) {
  const { user, logout } = useAuth(); const nav = useNavigate(); const [sheet, setSheet] = useState(false); const [unread, setUnread] = useState(0)
  const { installed } = useInstall()
  useEffect(() => { if (area === 'student') api.get('/notifications/unread_count/').then((r) => setUnread(r.data.count)).catch(() => {}) }, [area])
  useEffect(() => { document.body.style.overflow = sheet ? 'hidden' : ''; return () => { document.body.style.overflow = '' } }, [sheet])
  const items = NAV[area].filter(([to]) => !(user?.role === 'university_admin' && ['/admin/universities', '/admin/ai-usage', '/admin/system', '/admin/subscriptions'].includes(to)))
  const tabs = TABS[area]
  const role = user?.role.replace('_', ' ')
  const navLink = (to: string) => ({ isActive }: any) => `flex items-center justify-between rounded-lg px-3 py-2.5 text-sm ${isActive ? 'bg-brand-50 font-semibold text-brand-700 dark:bg-indigo-950 dark:text-indigo-200' : 'hover:bg-slate-100 dark:hover:bg-slate-800'}`
  return <div className="min-h-screen md:flex">
    <aside className="hidden w-60 shrink-0 border-r border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900 md:block">
      <div className="mb-4"><Logo /></div>
      <nav className="space-y-1" aria-label="Main">{items.map(([to, label]) => <NavLink key={to} to={to} end={to.split('/').length <= 2} className={navLink(to)}>{label}{label === 'Revision' && unread > 0 && <span className="badge bg-red-600 text-white">{unread}</span>}</NavLink>)}</nav>
    </aside>
    <div className="min-w-0 flex-1">
      <header className="safe-t sticky top-0 z-30 flex items-center justify-between gap-2 border-b border-slate-200 bg-white/95 px-4 py-2.5 backdrop-blur dark:border-slate-800 dark:bg-slate-900/95">
        <div className="md:hidden"><Logo /></div>
        <div className="hidden text-sm text-slate-500 md:block">{user?.full_name} <span className="badge bg-slate-100 dark:bg-slate-800">{role}</span></div>
        <div className="flex items-center gap-2">
          <span className="hidden sm:block"><ThemeBtn /></span>
          <button className="btn-ghost hidden md:inline-flex" onClick={async () => { await logout(); nav('/') }}>Log out</button>
          <button className="btn-ghost tap md:hidden" onClick={() => setSheet(true)} aria-label="More options">Menu</button>
        </div>
      </header>
      <OfflineBanner />
      <main className="app-content mx-auto max-w-6xl p-4 md:p-6"><Outlet /></main>
    </div>

    <nav className="safe-b fixed inset-x-0 bottom-0 z-30 border-t border-slate-200 bg-white/95 backdrop-blur dark:border-slate-800 dark:bg-slate-900/95 md:hidden" aria-label="Primary">
      <ul className="grid grid-cols-5">
        {tabs.map(([to, label]) => <li key={to}>
          <NavLink to={to} end={to.split('/').length <= 2} className={({ isActive }) => `flex flex-col items-center gap-1 px-1 py-2 text-[11px] ${isActive ? 'text-brand-600 dark:text-indigo-300' : 'text-slate-500 dark:text-slate-400'}`}>
            <Icon name={TAB_ICONS[label] || 'home'} />
            <span>{label}</span>
          </NavLink>
        </li>)}
        <li><button className="flex w-full flex-col items-center gap-1 px-1 py-2 text-[11px] text-slate-500 dark:text-slate-400" onClick={() => setSheet(true)} aria-label="More">
          <Icon name="more" /><span>More</span>
        </button></li>
      </ul>
    </nav>

    {sheet && <div className="fixed inset-0 z-50 md:hidden" role="dialog" aria-modal="true" aria-label="Menu">
      <div className="absolute inset-0 bg-slate-900/50" onClick={() => setSheet(false)} />
      <div className="safe-b absolute inset-x-0 bottom-0 max-h-[88vh] overflow-y-auto rounded-t-2xl bg-white p-4 shadow-xl dark:bg-slate-900">
        <div className="mb-3 flex items-center justify-between"><Logo /><button className="btn-ghost tap px-3" onClick={() => setSheet(false)} aria-label="Close">Close</button></div>
        <p className="mb-3 text-sm text-slate-500">{user?.full_name} <span className="badge bg-slate-100 dark:bg-slate-800">{role}</span></p>
        <nav className="grid grid-cols-2 gap-2" aria-label="All pages">
          {items.map(([to, label]) => <NavLink key={to} to={to} end={to.split('/').length <= 2} onClick={() => setSheet(false)} className={({ isActive }) => `rounded-lg border px-3 py-2.5 text-sm ${isActive ? 'border-brand-500 font-semibold text-brand-700 dark:text-indigo-200' : 'border-slate-200 dark:border-slate-700'}`}>{label}{label === 'Revision' && unread > 0 && <span className="badge ml-2 bg-red-600 text-white">{unread}</span>}</NavLink>)}
        </nav>
        <div className="mt-4 space-y-2">
          <InstallRow />
          {!installed && <p className="text-xs text-slate-500 dark:text-slate-400">Tip: the installed app opens full screen with its own icon.</p>}
          <div className="flex gap-2"><div className="flex-1"><ThemeBtn /></div><button className="btn-ghost flex-1" onClick={async () => { setSheet(false); await logout(); nav('/') }}>Log out</button></div>
        </div>
      </div>
    </div>}
  </div>
}
