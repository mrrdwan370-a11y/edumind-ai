import { FormEvent, useState } from 'react'
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom'
import { api } from '../lib/api'
import { homeFor, useAuth } from '../lib/auth'
import { Async, Badge, ErrorBox, Field, useAction } from '../components/ui'
import { useFetch } from '../lib/useFetch'

const FEATURES = [
  ['Student Knowledge Model', 'Bayesian Knowledge Tracing estimates what you know per topic and separates measured answers from estimates.'],
  ['Personal AI Tutor', 'Step by step help with hints, grounded in your course materials and your own learning history.'],
  ['Adaptive Learning Engine', 'A daily plan that picks what to study, what to revise, and how hard the next question should be.'],
  ['AI Quiz Generator', 'Multiple choice, true/false, short answer and multi-step problems built around your weak spots.'],
  ['Spaced Repetition', 'Review is scheduled when you are about to forget, and intervals adapt to your results.'],
  ['Analytics', 'Progress, accuracy trends, weaknesses and study time computed from your real answers.'],
  ['Course Documents', 'Upload PDF, DOCX or text. The tutor searches approved materials and cites them.'],
  ['For Universities', 'Teacher tools, class analytics, at-risk student detection and institutional reports.'],
]
export function Landing() {
  return <div className="space-y-16">
    <section className="py-10 text-center"><h1 className="mx-auto max-w-3xl text-4xl font-bold tracking-tight md:text-5xl">A private AI teacher for every student</h1>
      <p className="mx-auto mt-4 max-w-2xl text-lg text-slate-600 dark:text-slate-300">EduMind AI learns what you actually know, finds what you are forgetting, and builds the next step for you.</p>
      <div className="mt-6 flex justify-center gap-3"><Link to="/register" className="btn-primary">Start free</Link><Link to="/features" className="btn-ghost">See features</Link></div></section>
    <section className="grid gap-4 md:grid-cols-4">{FEATURES.slice(0, 4).map(([t, d]) => <div key={t} className="card"><h3 className="font-semibold">{t}</h3><p className="mt-2 text-sm text-slate-600 dark:text-slate-300">{d}</p></div>)}</section>
  </div>
}
export function Features() { return <div><h1 className="mb-6 text-3xl font-bold">Features</h1><div className="grid gap-4 md:grid-cols-2">{FEATURES.map(([t, d]) => <div key={t} className="card"><h3 className="font-semibold">{t}</h3><p className="mt-2 text-sm text-slate-600 dark:text-slate-300">{d}</p></div>)}</div></div> }
export function About() { return <div className="prose max-w-2xl dark:prose-invert"><h1 className="text-3xl font-bold">About EduMind AI</h1><p className="mt-4 text-slate-600 dark:text-slate-300">EduMind AI is built on one idea: adaptive learning beats generic answers. Every graded answer updates a model of what you know. Mastery scores are never invented. They come from your answers and a documented algorithm, and the app tells you which numbers are measured and which are estimates.</p></div> }

export function Pricing() {
  const { data, loading, error } = useFetch<any[]>('/plans/')
  const cents = (p: any) => (p.price_cents ? `$${(p.price_cents / 100).toFixed(0)}/${p.interval}` : p.code === 'free' ? '$0' : 'Contact us')
  const lim = (n: number) => (n < 0 ? 'Unlimited' : n)
  return <div><h1 className="mb-6 text-3xl font-bold">Pricing</h1><Async loading={loading} error={error}><div className="grid gap-4 md:grid-cols-4">{data?.map((p) => <div key={p.id} className="card flex flex-col">
    <h3 className="text-lg font-semibold">{p.name}</h3><p className="text-2xl font-bold">{cents(p)}</p><p className="mt-1 text-sm text-slate-500">{p.description}</p>
    <ul className="mt-3 flex-1 space-y-1 text-sm"><li>{lim(p.ai_messages_per_month)} AI messages / month</li><li>{lim(p.quizzes_per_month)} quizzes / month</li><li>{lim(p.documents_max)} documents</li>{p.features.filter((f: string) => f !== 'basic_progress').map((f: string) => <li key={f}>{f.replace(/_/g, ' ')}</li>)}</ul>
    <Link to={p.price_cents || p.code === 'free' ? '/register' : '/contact'} className="btn-primary mt-4">{p.price_cents || p.code === 'free' ? 'Get started' : 'Contact sales'}</Link></div>)}</div></Async></div>
}
export function Contact() {
  const [f, setF] = useState({ name: '', email: '', message: '' }); const a = useAction()
  const submit = async (e: FormEvent) => { e.preventDefault(); await a.run(async () => { await api.post('/contact/', f); setF({ name: '', email: '', message: '' }) }, 'Thanks, we received your message.') }
  return <form onSubmit={submit} className="card mx-auto max-w-lg space-y-3"><h1 className="text-2xl font-bold">Contact us</h1>
    <Field label="Name"><input className="input" required value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></Field>
    <Field label="Email"><input className="input" type="email" required value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} /></Field>
    <Field label="Message"><textarea className="input" rows={5} required maxLength={4000} value={f.message} onChange={(e) => setF({ ...f, message: e.target.value })} /></Field>
    <ErrorBox>{a.error}</ErrorBox>{a.ok && <p className="text-sm text-emerald-600">{a.ok}</p>}<button className="btn-primary" disabled={a.busy}>Send</button></form>
}
export function Login() {
  const { user, login } = useAuth(); const nav = useNavigate(); const loc: any = useLocation(); const a = useAction(); const [email, setEmail] = useState(''); const [pw, setPw] = useState('')
  if (user) return <Navigate to={loc.state?.from || homeFor(user.role)} replace />
  const submit = async (e: FormEvent) => { e.preventDefault(); const u = await a.run(() => login(email, pw)); if (u) nav(loc.state?.from || homeFor(u.role)) }
  return <form onSubmit={submit} className="card mx-auto max-w-sm space-y-3"><h1 className="text-2xl font-bold">Log in</h1>
    <Field label="Email"><input className="input" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} /></Field>
    <Field label="Password"><input className="input" type="password" autoComplete="current-password" required value={pw} onChange={(e) => setPw(e.target.value)} /></Field>
    <ErrorBox>{a.error}</ErrorBox><button className="btn-primary w-full" disabled={a.busy}>Log in</button><p className="text-sm">No account? <Link className="text-brand-600" to="/register">Register</Link></p></form>
}
export function Register() {
  const { register } = useAuth(); const nav = useNavigate(); const a = useAction(); const [f, setF] = useState({ first_name: '', last_name: '', email: '', password: '' })
  const submit = async (e: FormEvent) => { e.preventDefault(); const u = await a.run(() => register(f)); if (u) nav('/app') }
  return <form onSubmit={submit} className="card mx-auto max-w-sm space-y-3"><h1 className="text-2xl font-bold">Create your account</h1>
    <div className="grid grid-cols-2 gap-2"><Field label="First name"><input className="input" value={f.first_name} onChange={(e) => setF({ ...f, first_name: e.target.value })} /></Field><Field label="Last name"><input className="input" value={f.last_name} onChange={(e) => setF({ ...f, last_name: e.target.value })} /></Field></div>
    <Field label="Email"><input className="input" type="email" autoComplete="email" required value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} /></Field>
    <Field label="Password (8+ characters)"><input className="input" type="password" autoComplete="new-password" required minLength={8} value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} /></Field>
    <ErrorBox>{a.error}</ErrorBox><button className="btn-primary w-full" disabled={a.busy}>Create account</button><p className="text-sm">Have an account? <Link className="text-brand-600" to="/login">Log in</Link>. Teacher and admin accounts are created by your institution.</p></form>
}
