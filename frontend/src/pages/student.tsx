import { FormEvent, useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { Bar as RBar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api, results } from '../lib/api'
import { useFetch } from '../lib/useFetch'
import { Async, Badge, Bar, Empty, ErrorBox, Field, Page, Stat, levelColor, pct, useAction } from '../components/ui'
import { useAuth } from '../lib/auth'

const kindLabel: Record<string, string> = { study_next: 'Study next', revise: 'Revise', practice: 'Practice', prerequisite: 'Fix prerequisite' }

export function Dashboard() {
  const plan = useFetch<any>('/adaptive/today/'); const prog = useFetch<any>('/analytics/student/progress/'); const a = useAction()
  const mark = async (id: number, status: string) => { await a.run(() => api.post(`/adaptive/recommendations/${id}/status/`, { status })); plan.reload() }
  return <Page title="Dashboard" subtitle="Your plan for today, computed from your answers.">
    <Async loading={prog.loading} error={prog.error}>{prog.data && <div className="grid gap-4 md:grid-cols-4">
      <Stat label="Answers graded" value={prog.data.overall.answers_graded} /><Stat label="Accuracy (measured)" value={pct(prog.data.overall.accuracy)} />
      <Stat label="Avg. mastery (estimated)" value={pct(prog.data.overall.mean_estimated_mastery)} hint={`${prog.data.overall.topics_practiced}/${prog.data.overall.topics_in_scope} topics practiced`} />
      <Stat label="Study time, 7 days" value={`${prog.data.overall.study_minutes_7d} min`} /></div>}</Async>
    <div className="card"><h2 className="mb-3 font-semibold">Today's plan</h2><ErrorBox>{a.error}</ErrorBox>
      <Async loading={plan.loading} error={plan.error}>{plan.data?.items?.length ? <ul className="space-y-3">{plan.data.items.map((r: any) => <li key={r.id} className="flex flex-wrap items-start justify-between gap-3 rounded-lg border border-slate-200 p-3 dark:border-slate-800">
        <div className="max-w-xl"><div className="flex items-center gap-2"><Badge color={r.kind === 'revise' ? 'amber' : r.kind === 'prerequisite' ? 'red' : 'blue'}>{kindLabel[r.kind]}</Badge><Link className="font-medium text-brand-600" to={`/app/topics/${r.topic}`}>{r.topic_name}</Link><span className="text-xs text-slate-500">{r.subject_name} · ~{r.estimated_minutes} min · difficulty {r.target_difficulty}</span>{r.status !== 'pending' && <Badge color="green">{r.status}</Badge>}</div>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">{r.reason}</p></div>
        <div className="flex gap-2"><Link to={`/app/quizzes?topic=${r.topic}`} className="btn-primary">Practice</Link><button className="btn-ghost" onClick={() => mark(r.id, 'done')}>Done</button><button className="btn-ghost" onClick={() => mark(r.id, 'dismissed')}>Skip</button></div></li>)}</ul>
        : <Empty title="No plan items yet" hint={plan.data?.message || 'Enroll in a course to get started.'} action={<Link className="btn-primary" to="/app/courses">Browse courses</Link>} />}</Async>
      {plan.data?.limited_plan && <p className="mt-3 text-xs text-slate-500">Free plan shows up to 3 items. Upgrade for the full personalised plan.</p>}</div>
  </Page>
}

export function MyCourses() {
  const { data, loading, error, reload } = useFetch<any>('/courses/'); const a = useAction()
  const act = async (id: number, what: 'enroll' | 'unenroll') => { await a.run(() => api.post(`/courses/${id}/${what}/`)); reload() }
  return <Page title="My Courses"><ErrorBox>{a.error}</ErrorBox><Async loading={loading} error={error}>{results(data).length ? <div className="grid gap-4 md:grid-cols-2">{results(data).map((c: any) =>
    <div key={c.id} className="card"><div className="flex justify-between"><h3 className="font-semibold">{c.title}</h3>{c.enrolled && <Badge color="green">Enrolled</Badge>}</div><p className="text-sm text-slate-500">{c.code} · {c.teacher_name || 'No teacher'}</p><p className="mt-2 text-sm">{c.description}</p>
      <div className="mt-3 flex flex-wrap gap-2">{c.enrolled ? <><Link to={`/app/courses/${c.id}`} className="btn-primary">Open</Link><button className="btn-ghost" onClick={() => act(c.id, 'unenroll')}>Leave</button></> : <button className="btn-primary" onClick={() => act(c.id, 'enroll')}>Enroll</button>}</div></div>)}</div>
    : <Empty title="No courses available" hint="Ask your teacher or institution to publish a course." />}</Async></Page>
}
export function CourseDetail() {
  const { id } = useParams(); const { data, loading, error } = useFetch<any[]>(`/courses/${id}/topics/`); const docs = useFetch<any>(`/documents/?course=${id}`)
  const groups: Record<string, any[]> = {}; (data || []).forEach((t) => (groups[t.subject_name] ||= []).push(t))
  return <Page title="Course content"><Async loading={loading} error={error}>{Object.keys(groups).length ? Object.entries(groups).map(([s, ts]) => <div key={s} className="card"><Link to={`/app/subjects/${ts[0].subject}`} className="font-semibold text-brand-600">{s}</Link><ul className="mt-2 grid gap-1 md:grid-cols-2">{ts.map((t) => <li key={t.id}><Link className="text-sm hover:underline" to={`/app/topics/${t.id}`}>{t.name}</Link></li>)}</ul></div>) : <Empty title="No topics yet" />}</Async>
    <div className="card"><h3 className="mb-2 font-semibold">Approved materials</h3>{results(docs.data).length ? <ul className="text-sm">{results(docs.data).map((d: any) => <li key={d.id}>{d.title} <span className="text-slate-500">({d.file_type})</span></li>)}</ul> : <p className="text-sm text-slate-500">No materials uploaded.</p>}</div></Page>
}
export function SubjectDetail() {
  const { id } = useParams(); const { data, loading, error } = useFetch<any>(`/subjects/${id}/`); const k = useFetch<any>('/knowledge/profile/')
  const st: Record<number, any> = {}; k.data?.subjects?.forEach((s: any) => s.topics.forEach((t: any) => (st[t.topic] = t)))
  return <Page title={data?.name || 'Subject'} subtitle={data?.description}><Async loading={loading || k.loading} error={error}><div className="grid gap-3 md:grid-cols-2">{data?.topics.map((t: any) => <Link key={t.id} to={`/app/topics/${t.id}`} className="card block hover:border-brand-500"><div className="flex justify-between"><span className="font-medium">{t.name}</span>{st[t.id] ? <Badge color={levelColor(st[t.id].estimated.level)}>{st[t.id].estimated.level}</Badge> : <Badge>not started</Badge>}</div><p className="mt-1 text-sm text-slate-500">{t.description}</p><div className="mt-2"><Bar value={st[t.id]?.estimated.p_known ?? 0} /></div></Link>)}</div></Async></Page>
}
export function TopicDetail() {
  const { id } = useParams(); const nav = useNavigate(); const t = useFetch<any>(`/topics/${id}/`); const k = useFetch<any>(`/knowledge/topics/${id}/`); const a = useAction()
  const startAdaptive = async () => { const q = await a.run(() => api.post('/quizzes/adaptive/', { topic: id, count: 5 })); if (q) { const at = await a.run(() => api.post(`/quizzes/${q.data.id}/attempt/`)); if (at) nav(`/app/attempts/${at.data.id}`, { state: at.data }) } }
  return <Page title={t.data?.name || 'Topic'} subtitle={t.data?.subject_name} actions={<button className="btn-primary" onClick={startAdaptive} disabled={a.busy}>Adaptive practice</button>}>
    <ErrorBox>{a.error}</ErrorBox><Async loading={t.loading || k.loading} error={t.error}><p>{t.data?.description}</p>
      {k.data?.estimated ? <div className="grid gap-4 md:grid-cols-4"><Stat label="Answers (measured)" value={`${k.data.measured.correct}/${k.data.measured.attempts}`} /><Stat label="Estimated mastery" value={pct(k.data.estimated.p_known)} hint={k.data.estimated.evidence_sufficient ? '' : 'Low evidence: fewer than 3 answers'} />
        <Stat label="Retention now (estimated)" value={pct(k.data.estimated.retention_now)} /><Stat label="Level" value={<Badge color={levelColor(k.data.estimated.level)}>{k.data.estimated.level}</Badge>} /></div> : <Empty title="No evidence yet" hint="Answer a few questions to start building your model for this topic." />}
      <div className="flex gap-2"><Link className="btn-ghost" to={`/app/tutor?topic=${id}`}>Ask the tutor about this</Link></div></Async></Page>
}

export function Tutor() {
  const [convs, setConvs] = useState<any[]>([]); const [cur, setCur] = useState<any>(null); const [text, setText] = useState(''); const a = useAction(); const end = useRef<HTMLDivElement>(null)
  const status = useFetch<any>('/ai/status/')
  const loadList = () => api.get('/tutor/conversations/').then((r) => setConvs(results(r.data)))
  useEffect(() => { loadList() }, [])
  useEffect(() => { end.current?.scrollIntoView({ behavior: 'smooth' }) }, [cur?.messages?.length])
  const open = async (id: number) => setCur((await api.get(`/tutor/conversations/${id}/`)).data)
  const newConv = async () => { const r = await a.run(() => api.post('/tutor/conversations/', {})); if (r) { await loadList(); setCur({ ...r.data, messages: [] }) } }
  const send = async (e: FormEvent) => {
    e.preventDefault(); if (!text.trim()) return
    let c = cur; if (!c) { const r = await a.run(() => api.post('/tutor/conversations/', {})); if (!r) return; c = { ...r.data, messages: [] } }
    const content = text; setText('')
    const r = await a.run(() => api.post(`/tutor/conversations/${c.id}/messages/`, { content }))
    if (r) { await open(c.id); loadList() } else setText(content)
  }
  const cfg = status.data
  return <Page title="AI Tutor" subtitle="Hints first. Uses your knowledge profile and approved course material.">
    {cfg && !cfg.configured && <ErrorBox>{cfg.message} The tutor cannot answer until this is set.</ErrorBox>}
    {cfg?.usage && <p className="text-xs text-slate-500">AI messages this month: {cfg.usage.ai_messages.used}{cfg.usage.ai_messages.limit != null ? ` / ${cfg.usage.ai_messages.limit}` : ''} ({cfg.usage.plan_name} plan)</p>}
    <div className="grid gap-4 md:grid-cols-4"><div className="card space-y-2 md:col-span-1"><button className="btn-primary w-full" onClick={newConv}>New conversation</button>
      {convs.map((c) => <button key={c.id} onClick={() => open(c.id)} className={`block w-full truncate rounded-lg px-2 py-1 text-left text-sm ${cur?.id === c.id ? 'bg-brand-50 dark:bg-indigo-950' : 'hover:bg-slate-100 dark:hover:bg-slate-800'}`}>{c.title}</button>)}</div>
      <div className="card flex h-[60vh] flex-col md:col-span-3"><div className="flex-1 space-y-3 overflow-y-auto">{!cur?.messages?.length && <p className="text-sm text-slate-500">Ask a question to begin.</p>}
        {cur?.messages?.map((m: any) => <div key={m.id} className={`max-w-[85%] rounded-xl px-3 py-2 text-sm ${m.role === 'user' ? 'ml-auto bg-brand-600 text-white' : 'bg-slate-100 dark:bg-slate-800'}`}><p className="whitespace-pre-wrap">{m.content}</p>
          {m.citations?.length > 0 && <div className="mt-2 border-t border-slate-300 pt-1 text-xs text-slate-500">{m.citations.map((c: any) => <div key={c.n}>[{c.n}] {c.title}{c.page ? `, p.${c.page}` : ''} ({c.source === 'course_material' ? 'course material' : 'your upload'})</div>)}</div>}</div>)}
        {a.busy && <p className="text-sm text-slate-500">Thinking...</p>}<div ref={end} /></div>
        <ErrorBox>{a.error}</ErrorBox>
        <form onSubmit={send} className="mt-2 flex gap-2"><input className="input" value={text} onChange={(e) => setText(e.target.value)} placeholder="Ask anything about your courses" maxLength={4000} aria-label="Message" /><button className="btn-primary" disabled={a.busy}>Send</button></form></div></div></Page>
}

export function QuizCenter() {
  const quizzes = useFetch<any>('/quizzes/'); const topics = useFetch<any>('/topics/?page_size=200'); const nav = useNavigate(); const a = useAction(); const [topic, setTopic] = useState(new URLSearchParams(location.search).get('topic') || ''); const [count, setCount] = useState(5); const mis = useFetch<any[]>('/knowledge/mistakes/?resolved=0')
  const start = async (id: number) => { const r = await a.run(() => api.post(`/quizzes/${id}/attempt/`)); if (r) nav(`/app/attempts/${r.data.id}`) }
  const gen = async (kind: 'generate' | 'adaptive') => { if (!topic) return a.setError('Choose a topic first.'); const r = await a.run(() => api.post(`/quizzes/${kind}/`, { topic: Number(topic), count })); if (r) { quizzes.reload(); await start(r.data.id) } }
  const analyze = async () => { await a.run(() => api.post('/ai/analyze-mistakes/', {}), 'Analysis saved to your mistakes.'); mis.reload() }
  return <Page title="Quiz Center"><ErrorBox>{a.error}</ErrorBox>{a.ok && <p className="text-sm text-emerald-600">{a.ok}</p>}
    <div className="card space-y-3"><h2 className="font-semibold">Practice a topic</h2><div className="flex flex-wrap items-end gap-3"><Field label="Topic"><select className="input" value={topic} onChange={(e) => setTopic(e.target.value)}><option value="">Choose...</option>{results(topics.data).map((t: any) => <option key={t.id} value={t.id}>{t.subject_name}: {t.name}</option>)}</select></Field>
      <Field label="Questions"><input className="input w-24" type="number" min={1} max={10} value={count} onChange={(e) => setCount(Number(e.target.value))} /></Field>
      <button className="btn-primary" disabled={a.busy} onClick={() => gen('adaptive')}>Adaptive from question bank</button><button className="btn-ghost" disabled={a.busy} onClick={() => gen('generate')}>Generate with AI</button></div></div>
    <div className="card"><h2 className="mb-2 font-semibold">Available quizzes</h2><Async loading={quizzes.loading} error={quizzes.error}>{results(quizzes.data).length ? <ul className="divide-y divide-slate-200 dark:divide-slate-800">{results(quizzes.data).map((q: any) => <li key={q.id} className="flex items-center justify-between py-2"><div><p className="font-medium">{q.title}</p><p className="text-xs text-slate-500">{q.question_count} questions · {q.source} · difficulty {q.difficulty}</p></div><button className="btn-primary" disabled={a.busy} onClick={() => start(q.id)}>Start</button></li>)}</ul> : <Empty title="No quizzes yet" hint="Enroll in a course or generate a practice quiz." />}</Async></div>
    <div className="card"><div className="mb-2 flex items-center justify-between"><h2 className="font-semibold">Open mistakes</h2>{!!mis.data?.length && <button className="btn-ghost" onClick={analyze} disabled={a.busy}>Analyze with AI</button>}</div>
      {mis.data?.length ? <ul className="space-y-2 text-sm">{mis.data.map((m) => <li key={m.id} className="rounded-lg border border-slate-200 p-2 dark:border-slate-800"><p className="font-medium">{m.prompt}</p><p className="text-slate-500">You: {m.your_last_response || '(blank)'} · Correct: {m.correct_answer} · missed {m.occurrences}x</p>{m.analysis && <p className="mt-1 text-brand-700 dark:text-indigo-300">{m.analysis}</p>}</li>)}</ul> : <p className="text-sm text-slate-500">No unresolved mistakes.</p>}</div></Page>
}

export function TakeQuiz() {
  const { id } = useParams(); const nav = useNavigate(); const att = useFetch<any>(`/attempts/${id}/`); const [i, setI] = useState(0); const [resp, setResp] = useState(''); const [conf, setConf] = useState(3); const [res, setRes] = useState<any>(null); const [summary, setSummary] = useState<any>(null); const t0 = useRef(Date.now()); const a = useAction()
  const qs: any[] = att.data?.questions || []; const q = qs[i]
  useEffect(() => { t0.current = Date.now() }, [i])
  if (att.data && att.data.status === 'completed' && !summary) return <Page title="Quiz completed"><p>This attempt is finished. Score: {pct(att.data.score)}.</p><Link className="btn-primary" to="/app/quizzes">Back to Quiz Center</Link></Page>
  const submit = async () => { const r = await a.run(() => api.post(`/attempts/${id}/answer/`, { question: q.id, response: resp, response_time_ms: Date.now() - t0.current, confidence: conf })); if (r) setRes(r.data) }
  const next = async () => { setRes(null); setResp(''); if (i + 1 < qs.length) setI(i + 1); else { const r = await a.run(() => api.post(`/attempts/${id}/complete/`)); if (r) setSummary(r.data) } }
  if (summary) return <Page title="Results"><div className="grid gap-4 md:grid-cols-3"><Stat label="Score" value={pct(summary.score)} /><Stat label="Answered" value={`${summary.answered}/${summary.total_questions}`} /><Stat label="Awaiting review" value={summary.pending_review} /></div><p className="text-sm text-slate-500">{summary.note}</p>
    <div className="space-y-2">{summary.results.map((r: any) => <div key={r.answer} className="card text-sm"><div className="flex gap-2">{r.is_correct === null ? <Badge color="amber">pending review</Badge> : r.is_correct ? <Badge color="green">correct</Badge> : <Badge color="red">incorrect</Badge>}<span>Your answer: {r.response || '(blank)'}</span></div>{r.explanation && <p className="mt-1 text-slate-500">{r.explanation}</p>}</div>)}</div><div className="flex gap-2"><Link className="btn-primary" to="/app/knowledge">View knowledge profile</Link><Link className="btn-ghost" to="/app/quizzes">Quiz Center</Link></div></Page>
  return <Page title={att.data?.quiz_title || 'Quiz'} subtitle={qs.length ? `Question ${i + 1} of ${qs.length}` : ''}><Async loading={att.loading} error={att.error}>{q && <div className="card space-y-4"><p className="text-lg font-medium whitespace-pre-wrap">{q.prompt}</p>
    {q.qtype === 'mcq' && <div className="space-y-2" role="radiogroup">{q.options.map((o: string) => <label key={o} className={`flex cursor-pointer items-center gap-2 rounded-lg border p-2 ${resp === o ? 'border-brand-500 bg-brand-50 dark:bg-indigo-950' : 'border-slate-300 dark:border-slate-700'}`}><input type="radio" disabled={!!res} checked={resp === o} onChange={() => setResp(o)} />{o}</label>)}</div>}
    {q.qtype === 'tf' && <div className="flex gap-2">{['true', 'false'].map((o) => <button key={o} disabled={!!res} onClick={() => setResp(o)} className={resp === o ? 'btn-primary' : 'btn-ghost'}>{o === 'true' ? 'True' : 'False'}</button>)}</div>}
    {(q.qtype === 'short' || q.qtype === 'steps') && <textarea className="input" rows={q.qtype === 'steps' ? 6 : 2} disabled={!!res} value={resp} onChange={(e) => setResp(e.target.value)} placeholder={q.qtype === 'steps' ? 'Show your steps' : 'Your answer'} />}
    {!res && <div className="flex flex-wrap items-center gap-3"><label className="text-sm">Confidence <select className="input inline w-auto" value={conf} onChange={(e) => setConf(Number(e.target.value))}>{[1, 2, 3, 4, 5].map((n) => <option key={n}>{n}</option>)}</select></label><button className="btn-primary" disabled={a.busy || !resp} onClick={submit}>Submit answer</button></div>}
    <ErrorBox>{a.error}</ErrorBox>
    {res && <div className={`rounded-lg p-3 text-sm ${res.pending_review ? 'bg-amber-50 dark:bg-amber-950' : res.is_correct ? 'bg-emerald-50 dark:bg-emerald-950' : 'bg-red-50 dark:bg-red-950'}`}><p className="font-semibold">{res.pending_review ? 'Needs teacher review' : res.is_correct ? 'Correct' : 'Not quite'}{res.graded_by === 'ai' && ' (graded by AI)'}</p>{res.feedback && <p>{res.feedback}</p>}{res.correct_answer && <p>Correct answer: {res.correct_answer}</p>}{res.explanation && <p className="mt-1">{res.explanation}</p>}{res.solution_steps?.length > 0 && <ol className="ml-4 list-decimal">{res.solution_steps.map((s: string, k: number) => <li key={k}>{s}</li>)}</ol>}
      {res.topic_state && <p className="mt-2 text-xs text-slate-500">Estimated mastery of this topic is now {pct(res.topic_state.estimated.p_known)}.</p>}<button className="btn-primary mt-3" onClick={next}>{i + 1 < qs.length ? 'Next question' : 'Finish quiz'}</button></div>}</div>}</Async></Page>
}

export function LearningPath() {
  const { data, loading, error } = useFetch<any>('/adaptive/learning-path/'); const col: any = { done: 'green', next: 'blue', available: 'gray', locked: 'red' }
  return <Page title="Learning Path" subtitle="Topics in prerequisite order."><Async loading={loading} error={error}>{data?.path?.length ? <ol className="space-y-2">{data.path.map((p: any, n: number) => <li key={p.topic} className="card flex items-center justify-between"><div><span className="mr-2 text-slate-400">{n + 1}</span><Link className="font-medium text-brand-600" to={`/app/topics/${p.topic}`}>{p.name}</Link> <span className="text-xs text-slate-500">{p.subject_name}</span></div><div className="flex items-center gap-2">{p.p_known != null && <span className="text-xs text-slate-500">est. {pct(p.p_known)}</span>}<Badge color={col[p.status]}>{p.status}</Badge></div></li>)}</ol> : <Empty title="No topics in your path" hint="Enroll in a course first." />}</Async>
    {error.includes('plan') && <Link to="/app/settings" className="btn-primary">See plans</Link>}</Page>
}

export function Knowledge() {
  const { data, loading, error } = useFetch<any>('/knowledge/profile/')
  return <Page title="Knowledge Profile" subtitle="Measured evidence and model estimates are shown separately."><Async loading={loading} error={error}>
    {data?.subjects?.length ? data.subjects.map((s: any) => <div key={s.subject} className="card space-y-3"><div className="flex justify-between"><h2 className="font-semibold">{s.name}</h2><span className="text-sm text-slate-500">{s.topics_practiced}/{s.topics_total} topics practiced · avg est. {pct(s.mean_p_known_practiced)}</span></div>
      <div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead className="text-xs uppercase text-slate-500"><tr><th className="py-1">Topic</th><th>Measured</th><th>Est. mastery</th><th>Retention now</th><th>Next correct (pred.)</th><th>Level</th></tr></thead><tbody>{s.topics.map((t: any) => <tr key={t.topic} className="border-t border-slate-200 dark:border-slate-800"><td className="py-2"><Link className="text-brand-600" to={`/app/topics/${t.topic}`}>{t.topic_name}</Link></td><td>{t.measured.correct}/{t.measured.attempts} ({pct(t.measured.accuracy)})</td><td className="w-40"><Bar value={t.estimated.p_known} /><span className="text-xs">{pct(t.estimated.p_known)}</span></td><td>{pct(t.estimated.retention_now)}</td><td>{pct(t.estimated.predicted_next_correct)}</td><td><Badge color={levelColor(t.estimated.level)}>{t.estimated.level}</Badge></td></tr>)}</tbody></table></div></div>)
      : <Empty title="No evidence yet" hint="Take a quiz and your profile will appear here." action={<Link to="/app/quizzes" className="btn-primary">Open Quiz Center</Link>} />}
    {data?.method && <details className="card text-sm"><summary className="cursor-pointer font-medium">How are these numbers calculated?</summary><ul className="mt-2 space-y-2">{Object.entries(data.method).map(([k, v]) => <li key={k}><b>{k.replace(/_/g, ' ')}:</b> {String(v)}</li>)}</ul></details>}</Async></Page>
}

export function Revision() {
  const { data, loading, error } = useFetch<any>('/adaptive/revision/'); const nav = useNavigate(); const a = useAction()
  const go = async (topic: number) => { const q = await a.run(() => api.post('/quizzes/adaptive/', { topic, count: 5 })); if (q) { const at = await a.run(() => api.post(`/quizzes/${q.data.id}/attempt/`)); if (at) nav(`/app/attempts/${at.data.id}`) } }
  return <Page title="Revision Center" subtitle="Spaced repetition: review topics just before you forget them."><ErrorBox>{a.error}</ErrorBox><Async loading={loading} error={error}>{data?.items?.length ? <div className="card overflow-x-auto"><table className="w-full text-left text-sm"><thead className="text-xs uppercase text-slate-500"><tr><th>Topic</th><th>Due</th>{data.advanced && <><th>Est. retention</th><th>Last review recall (measured)</th><th>Interval</th></>}<th /></tr></thead><tbody>{data.items.map((r: any) => <tr key={r.topic} className="border-t border-slate-200 dark:border-slate-800"><td className="py-2">{r.topic_name}</td><td>{r.is_due ? <Badge color="amber">due now</Badge> : new Date(r.due_at).toLocaleDateString()}</td>{data.advanced && <><td>{pct(r.estimated_retention_now)}</td><td>{pct(r.measured_recall_at_last_review)}</td><td>{r.interval_days}d</td></>}<td><button className="btn-primary" disabled={a.busy} onClick={() => go(r.topic)}>Review</button></td></tr>)}</tbody></table>{!data.advanced && <p className="mt-2 text-xs text-slate-500">Free plan shows due topics only. Pro adds retention forecasts and intervals.</p>}</div>
    : <Empty title="Nothing to revise yet" hint="Topics appear here after you practice them." />}</Async></Page>
}

export function Analytics() {
  const { data, loading, error } = useFetch<any>('/analytics/student/progress/'); const hist = useFetch<any>('/analytics/student/history/'); const adv = data?.advanced
  return <Page title="Analytics"><Async loading={loading} error={error}>{data && <>
    <div className="grid gap-4 md:grid-cols-4"><Stat label="Quizzes completed" value={data.overall.quizzes_completed} /><Stat label="Accuracy (measured)" value={pct(data.overall.accuracy)} /><Stat label="Mastered topics" value={data.overall.mastered_topics} /><Stat label="Total study time" value={`${data.overall.study_minutes_total} min`} /></div>
    <div className="card"><h2 className="mb-2 font-semibold">Weekly activity</h2><div className="h-56"><ResponsiveContainer><BarChart data={data.weekly_activity.map((w: any) => ({ ...w, week: w.week_start.slice(5) }))}><CartesianGrid strokeDasharray="3 3" /><XAxis dataKey="week" /><YAxis allowDecimals={false} /><Tooltip /><RBar dataKey="answers" fill="#6366f1" name="Answers" /></BarChart></ResponsiveContainer></div></div>
    {adv?.locked ? <div className="card"><p>{adv.detail}</p><Link to="/app/settings" className="btn-primary mt-2">Upgrade</Link></div> : adv && <>
      <div className="card"><h2 className="mb-2 font-semibold">Accuracy trend (30 days)</h2>{adv.accuracy_trend.length ? <div className="h-56"><ResponsiveContainer><LineChart data={adv.accuracy_trend}><CartesianGrid strokeDasharray="3 3" /><XAxis dataKey="date" /><YAxis domain={[0, 1]} /><Tooltip /><Line dataKey="accuracy" stroke="#6366f1" /></LineChart></ResponsiveContainer></div> : <p className="text-sm text-slate-500">No answers in the last 30 days.</p>}</div>
      <div className="grid gap-4 md:grid-cols-2"><div className="card"><h2 className="font-semibold">Improvement</h2>{adv.improvement.rate == null ? <p className="text-sm text-slate-500">{adv.improvement.note}</p> : <p className="text-2xl font-semibold">{adv.improvement.rate > 0 ? '+' : ''}{Math.round(adv.improvement.rate * 100)} pts <span className="text-sm font-normal text-slate-500">vs previous 14 days</span></p>}</div>
        <div className="card"><h2 className="font-semibold">Weak topics</h2>{adv.weaknesses.length ? <ul className="text-sm">{adv.weaknesses.map((w: any) => <li key={w.topic}>{w.topic_name}: est. {pct(w.estimated_mastery)} ({w.attempts} answers)</li>)}</ul> : <p className="text-sm text-slate-500">None detected (needs 3+ answers per topic).</p>}</div></div></>}
    <div className="card"><h2 className="mb-2 font-semibold">Learning history</h2>{hist.data?.attempts?.length ? <ul className="text-sm">{hist.data.attempts.map((a: any) => <li key={a.id} className="flex justify-between border-t border-slate-200 py-1 dark:border-slate-800"><span>{a.quiz}</span><span>{a.status === 'completed' ? pct(a.score) : 'in progress'} · {new Date(a.started_at).toLocaleDateString()}</span></li>)}</ul> : <p className="text-sm text-slate-500">No quiz history yet.</p>}</div></>}</Async></Page>
}

export function Settings() {
  const { user, refreshUser } = useAuth(); const prof = useFetch<any>(user?.role === 'student' ? '/students/me/' : null); const sub = useFetch<any>('/subscription/'); const plans = useFetch<any[]>('/plans/'); const a = useAction(); const b = useAction(); const c = useAction()
  const [p, setP] = useState<any>(null); const [pw, setPw] = useState({ old_password: '', new_password: '' }); const [name, setName] = useState({ first_name: user?.first_name || '', last_name: user?.last_name || '' })
  useEffect(() => { if (prof.data) setP(prof.data) }, [prof.data])
  const upgrade = async (code: string) => { const r = await c.run(() => api.post('/subscription/checkout/', { plan: code, return_url: location.origin })); if (r) { if (r.data.provider === 'mock') { await api.post(`/payments/${r.data.payment}/mock-confirm/`, {}); sub.reload() } else location.href = r.data.checkout_url } }
  return <Page title="Settings">
    <form className="card space-y-3" onSubmit={async (e) => { e.preventDefault(); await a.run(async () => { await api.patch('/auth/me/', name); if (p) await api.patch('/students/me/', p); await refreshUser() }, 'Saved.') }}><h2 className="font-semibold">Profile</h2>
      <div className="grid gap-3 md:grid-cols-2"><Field label="First name"><input className="input" value={name.first_name} onChange={(e) => setName({ ...name, first_name: e.target.value })} /></Field><Field label="Last name"><input className="input" value={name.last_name} onChange={(e) => setName({ ...name, last_name: e.target.value })} /></Field>
        {p && <><Field label="Grade / level"><input className="input" value={p.grade_level} onChange={(e) => setP({ ...p, grade_level: e.target.value })} /></Field><Field label="Daily goal (minutes)"><input className="input" type="number" min={5} max={600} value={p.daily_goal_minutes} onChange={(e) => setP({ ...p, daily_goal_minutes: Number(e.target.value) })} /></Field>
          <Field label="Preferred style"><select className="input" value={p.preferred_style} onChange={(e) => setP({ ...p, preferred_style: e.target.value })}>{['unspecified', 'visual', 'reading', 'examples', 'practice'].map((s) => <option key={s}>{s}</option>)}</select></Field><Field label="Goals"><input className="input" value={p.goals} onChange={(e) => setP({ ...p, goals: e.target.value })} /></Field></>}</div>
      <ErrorBox>{a.error}</ErrorBox>{a.ok && <p className="text-sm text-emerald-600">{a.ok}</p>}<button className="btn-primary" disabled={a.busy}>Save</button></form>
    <form className="card space-y-3" onSubmit={async (e) => { e.preventDefault(); await b.run(() => api.post('/auth/change-password/', pw), 'Password updated.'); setPw({ old_password: '', new_password: '' }) }}><h2 className="font-semibold">Change password</h2>
      <div className="grid gap-3 md:grid-cols-2"><Field label="Current password"><input className="input" type="password" autoComplete="current-password" required value={pw.old_password} onChange={(e) => setPw({ ...pw, old_password: e.target.value })} /></Field><Field label="New password"><input className="input" type="password" autoComplete="new-password" required value={pw.new_password} onChange={(e) => setPw({ ...pw, new_password: e.target.value })} /></Field></div>
      <ErrorBox>{b.error}</ErrorBox>{b.ok && <p className="text-sm text-emerald-600">{b.ok}</p>}<button className="btn-primary" disabled={b.busy}>Update password</button></form>
    <div className="card space-y-3"><h2 className="font-semibold">Subscription</h2><Async loading={sub.loading} error={sub.error}>{sub.data && <><p>Current plan: <b>{sub.data.plan.name}</b>{sub.data.via_university && ' (provided by your university)'}</p>
      <div className="grid gap-3 md:grid-cols-2"><div><p className="text-sm">AI messages: {sub.data.usage.ai_messages.used}/{sub.data.usage.ai_messages.limit ?? 'unlimited'}</p><Bar value={sub.data.usage.ai_messages.limit ? sub.data.usage.ai_messages.used / sub.data.usage.ai_messages.limit : 0} /></div><div><p className="text-sm">Quizzes started: {sub.data.usage.quizzes.used}/{sub.data.usage.quizzes.limit ?? 'unlimited'}</p><Bar value={sub.data.usage.quizzes.limit ? sub.data.usage.quizzes.used / sub.data.usage.quizzes.limit : 0} /></div></div>
      <ErrorBox>{c.error}</ErrorBox><div className="flex flex-wrap gap-2">{plans.data?.filter((x) => x.price_cents > 0 && x.code !== sub.data.plan.code).map((x) => <button key={x.code} className="btn-primary" disabled={c.busy} onClick={() => upgrade(x.code)}>Upgrade to {x.name} (${x.price_cents / 100}/{x.interval})</button>)}
        {sub.data.subscription && sub.data.plan.code !== 'free' && sub.data.subscription.status === 'active' && <button className="btn-ghost" onClick={async () => { await c.run(() => api.post('/subscription/cancel/')); sub.reload() }}>Cancel subscription</button>}</div>
      <p className="text-xs text-slate-500">Payments run through a hosted provider. This app never stores card details.</p></>}</Async></div></Page>
}
