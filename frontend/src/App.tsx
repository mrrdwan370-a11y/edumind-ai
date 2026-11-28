import { ReactNode } from 'react'
import { BrowserRouter, Navigate, Route, Routes, useLocation } from 'react-router-dom'
import { AuthProvider, homeFor, useAuth } from './lib/auth'
import { AppLayout, PublicLayout } from './components/Layout'
import { Spinner } from './components/ui'
import * as P from './pages/public'
import * as S from './pages/student'
import * as T from './pages/staff'

function Guard({ roles, children }: { roles: string[]; children: ReactNode }) {
  const { user, loading } = useAuth(); const loc = useLocation()
  if (loading) return <Spinner />
  if (!user) return <Navigate to="/login" state={{ from: loc.pathname }} replace />
  if (!roles.includes(user.role)) return <Navigate to={homeFor(user.role)} replace />
  return <>{children}</>
}
const NotFound = () => <div className="card mx-auto max-w-md text-center"><h1 className="text-xl font-semibold">Page not found</h1></div>

export default function App() {
  return <AuthProvider><BrowserRouter><Routes>
    <Route element={<PublicLayout />}><Route path="/" element={<P.Landing />} /><Route path="/features" element={<P.Features />} /><Route path="/pricing" element={<P.Pricing />} /><Route path="/about" element={<P.About />} /><Route path="/contact" element={<P.Contact />} /><Route path="/login" element={<P.Login />} /><Route path="/register" element={<P.Register />} /><Route path="/billing/success" element={<Navigate to="/app/settings" />} /><Route path="/billing/cancel" element={<Navigate to="/app/settings" />} /></Route>
    <Route path="/app" element={<Guard roles={['student']}><AppLayout area="student" /></Guard>}>
      <Route index element={<S.Dashboard />} /><Route path="courses" element={<S.MyCourses />} /><Route path="courses/:id" element={<S.CourseDetail />} /><Route path="subjects/:id" element={<S.SubjectDetail />} /><Route path="topics/:id" element={<S.TopicDetail />} />
      <Route path="tutor" element={<S.Tutor />} /><Route path="quizzes" element={<S.QuizCenter />} /><Route path="attempts/:id" element={<S.TakeQuiz />} /><Route path="path" element={<S.LearningPath />} /><Route path="knowledge" element={<S.Knowledge />} /><Route path="revision" element={<S.Revision />} /><Route path="analytics" element={<S.Analytics />} /><Route path="settings" element={<S.Settings />} /></Route>
    <Route path="/teacher" element={<Guard roles={['teacher']}><AppLayout area="teacher" /></Guard>}><Route index element={<T.TeacherDashboard />} /><Route path="courses" element={<T.TeacherCourses />} /><Route path="upload" element={<T.ContentUpload />} /><Route path="quizzes" element={<T.QuizBuilder />} /><Route path="students" element={<T.StudentAnalytics />} /><Route path="settings" element={<S.Settings />} /></Route>
    <Route path="/admin" element={<Guard roles={['university_admin', 'super_admin']}><AppLayout area="admin" /></Guard>}><Route index element={<T.AdminDashboard />} /><Route path="users" element={<T.AdminUsers />} /><Route path="universities" element={<T.AdminUniversities />} /><Route path="courses" element={<T.AdminCourses />} /><Route path="subscriptions" element={<T.AdminSubscriptions />} /><Route path="ai-usage" element={<T.AdminAIUsage />} /><Route path="reports" element={<T.AdminReports />} /><Route path="system" element={<T.AdminSystem />} /></Route>
    <Route path="*" element={<NotFound />} />
  </Routes></BrowserRouter></AuthProvider>
}
