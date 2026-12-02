import { lazy, Suspense, useEffect, type ReactNode } from 'react'
import { Navigate, Route, Routes, useLocation } from 'react-router-dom'
import { refreshSession } from './api/client'
import AppShell from './components/AppShell'
import { Spinner } from './components/ui'
import { LoginPage, RegisterPage } from './features/auth/AuthPages'
import { useAppSelector } from './store'

const OnboardingPage = lazy(() => import('./features/onboarding/OnboardingPage'))
const DashboardPage = lazy(() => import('./features/dashboard/DashboardPage'))
const DiaryPage = lazy(() => import('./features/nutrition/DiaryPage'))
const MealPlanPage = lazy(() => import('./features/mealplans/MealPlanPage'))
const BudgetPage = lazy(() => import('./features/budget/BudgetPage'))
const WorkoutsPage = lazy(() => import('./features/workouts/WorkoutsPage'))
const CardioPage = lazy(() => import('./features/cardio/CardioPage'))
const LessonsPage = lazy(() => import('./features/lessons/LessonsPage'))
const CoachPage = lazy(() => import('./features/coach/CoachPage'))
const BodyPage = lazy(() => import('./features/body/BodyPage'))
const ReportsPage = lazy(() => import('./features/analytics/ReportsPage'))
const RemindersPage = lazy(() => import('./features/reminders/RemindersPage'))
const SettingsPage = lazy(() => import('./features/settings/SettingsPage'))

function RequireAuth({ children, onboarding = false }: { children: ReactNode; onboarding?: boolean }) {
  const { status, user } = useAppSelector((s) => s.auth)
  const location = useLocation()
  if (status === 'unknown') return <Spinner />
  if (status === 'anonymous') return <Navigate to="/login" replace state={{ from: location }} />
  if (!onboarding && !user?.onboarding_complete) return <Navigate to="/onboarding" replace />
  return <>{children}</>
}

export default function App() {
  const status = useAppSelector((s) => s.auth.status)
  useEffect(() => {
    if (status === 'unknown') void refreshSession() // restore session from the httpOnly refresh cookie
  }, [status])

  return (
    <Suspense fallback={<Spinner />}>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route path="/onboarding" element={<RequireAuth onboarding><OnboardingPage /></RequireAuth>} />
        <Route element={<RequireAuth><AppShell /></RequireAuth>}>
          <Route index element={<DashboardPage />} />
          <Route path="diary" element={<DiaryPage />} />
          <Route path="meal-plans" element={<MealPlanPage />} />
          <Route path="budget" element={<BudgetPage />} />
          <Route path="workouts" element={<WorkoutsPage />} />
          <Route path="cardio" element={<CardioPage />} />
          <Route path="lessons" element={<LessonsPage />} />
          <Route path="coach" element={<CoachPage />} />
          <Route path="body" element={<BodyPage />} />
          <Route path="reports" element={<ReportsPage />} />
          <Route path="reminders" element={<RemindersPage />} />
          <Route path="settings" element={<SettingsPage />} />
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Suspense>
  )
}
