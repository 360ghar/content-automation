import { BrowserRouter, Routes, Route, Navigate, Outlet } from 'react-router-dom'
import { Suspense, lazy, useEffect, useState } from 'react'
import { Layout } from '@/components/layout/Layout'
import { ProtectedRoute } from '@/components/layout/ProtectedRoute'
import { LoadingScreen } from '@/components/LoadingScreen'
import { AuthLayout } from '@/pages/auth/AuthLayout'
import { useAuthStore } from '@/stores/authStore'

const DashboardPage = lazy(() => 
  import('@/pages/DashboardPage').then(m => ({ default: () => <m.DashboardPage /> }))
)
const ProjectPage = lazy(() => 
  import('@/pages/ProjectPage').then(m => ({ default: m.default }))
)
const PipelineDashboardPage = lazy(() =>
  import('@/pages/PipelineDashboardPage').then(m => ({ default: m.default }))
)
const ProjectDetailsPage = lazy(() =>
  import('@/pages/ProjectDetailsPage').then(m => ({ default: m.default }))
)
const SettingsPage = lazy(() => 
  import('@/pages/SettingsPage').then(m => ({ default: () => <m.SettingsPage /> }))
)
const HelpPage = lazy(() => 
  import('@/pages/HelpPage').then(m => ({ default: () => <m.HelpPage /> }))
)
const VideosPage = lazy(() =>
  import('@/pages/VideosPage').then(m => ({ default: () => <m.VideosPage /> }))
)
const TemplatesPage = lazy(() =>
  import('@/pages/TemplatesPage').then(m => ({ default: () => <m.TemplatesPage /> }))
)
const AIStudioPage = lazy(() =>
  import('@/pages/AIStudioPage').then(m => ({ default: () => <m.AIStudioPage /> }))
)
const ProfilePage = lazy(() =>
  import('@/pages/ProfilePage').then(m => ({ default: () => <m.ProfilePage /> }))
)
const SearchPage = lazy(() =>
  import('@/pages/SearchPage').then(m => ({ default: () => <m.SearchPage /> }))
)
const LoginPage = lazy(() => 
  import('@/pages/auth/LoginPage').then(m => ({ default: () => <m.LoginPage /> }))
)
const SignupPage = lazy(() => 
  import('@/pages/auth/SignupPage').then(m => ({ default: () => <m.SignupPage /> }))
)
const ForgotPasswordPage = lazy(() => 
  import('@/pages/auth/ForgotPasswordPage').then(m => ({ default: () => <m.ForgotPasswordPage /> }))
)
const ResetPasswordPage = lazy(() =>
  import('@/pages/auth/ResetPasswordPage').then(m => ({ default: () => <m.ResetPasswordPage /> }))
)
const EmailVerificationSentPage = lazy(() =>
  import('@/pages/auth/EmailVerificationSentPage').then(m => ({ default: () => <m.EmailVerificationSentPage /> }))
)
const VerifyEmailPage = lazy(() =>
  import('@/pages/auth/VerifyEmailPage').then(m => ({ default: () => <m.VerifyEmailPage /> }))
)
const LandingPage = lazy(() =>
  import('@/pages/LandingPage').then(m => ({ default: m.default }))
)

function useResolvedAuthState() {
  const { isAuthenticated, session, checkSession, isLoading } = useAuthStore()
  const [isResolved, setIsResolved] = useState(!session?.access_token)

  useEffect(() => {
    let isActive = true

    const resolveSession = async () => {
      if (!session?.access_token) {
        setIsResolved(true)
        return
      }

      setIsResolved(false)
      await checkSession()

      if (isActive) {
        setIsResolved(true)
      }
    }

    void resolveSession()

    return () => {
      isActive = false
    }
  }, [checkSession, session?.access_token])

  return {
    isAuthenticated,
    hasSessionToken: !!session?.access_token,
    isChecking: !isResolved || isLoading,
  }
}

function AuthAwareFallback() {
  const { isAuthenticated, hasSessionToken, isChecking } = useResolvedAuthState()

  if (hasSessionToken && isChecking) {
    return <LoadingScreen />
  }

  return <Navigate to={isAuthenticated ? '/dashboard' : '/'} replace />
}

function HomeRoute() {
  const { isAuthenticated, hasSessionToken, isChecking } = useResolvedAuthState()

  if (hasSessionToken && isChecking) {
    return <LoadingScreen />
  }

  if (isAuthenticated) {
    return <Navigate to="/dashboard" replace />
  }

  return <LandingPage />
}

function GuestOnlyRoute() {
  const { isAuthenticated, hasSessionToken, isChecking } = useResolvedAuthState()

  if (hasSessionToken && isChecking) {
    return <LoadingScreen />
  }

  if (isAuthenticated) {
    return <Navigate to="/dashboard" replace />
  }

  return <AuthLayout><Outlet /></AuthLayout>
}

function App() {
  return (
    <BrowserRouter>
      <Suspense fallback={<LoadingScreen />}>
        <Routes>
          <Route path="/" element={<HomeRoute />} />
          <Route element={<GuestOnlyRoute />}>
            <Route path="/login" element={<LoginPage />} />
            <Route path="/signup" element={<SignupPage />} />
            <Route path="/forgot-password" element={<ForgotPasswordPage />} />
            <Route path="/reset-password" element={<ResetPasswordPage />} />
            <Route path="/email-verification-sent" element={<EmailVerificationSentPage />} />
            <Route path="/verify-email" element={<VerifyEmailPage />} />
          </Route>

          <Route
            element={
              <ProtectedRoute>
                <Layout><Outlet /></Layout>
              </ProtectedRoute>
            }
          >
            <Route path="/dashboard" element={<DashboardPage />} />
            <Route path="/videos" element={<VideosPage />} />
            <Route path="/templates" element={<TemplatesPage />} />
            <Route path="/ai-studio" element={<AIStudioPage />} />
            <Route path="/profile" element={<ProfilePage />} />
            <Route path="/search" element={<SearchPage />} />
            <Route path="/settings" element={<SettingsPage />} />
            <Route path="/help" element={<HelpPage />} />
          </Route>

          <Route element={<ProtectedRoute><Outlet /></ProtectedRoute>}>
            <Route path="/project/new" element={<ProjectPage />} />
            <Route path="/project/:id" element={<ProjectPage />} />
            <Route path="/project/:id/dashboard" element={<PipelineDashboardPage />} />
            <Route path="/project/:id/details" element={<ProjectDetailsPage />} />
          </Route>

          <Route path="*" element={<AuthAwareFallback />} />
        </Routes>
      </Suspense>
    </BrowserRouter>
  )
}

export default App
