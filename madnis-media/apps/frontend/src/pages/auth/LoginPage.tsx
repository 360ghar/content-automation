import { useState } from 'react'
import { Link, useNavigate, useLocation } from 'react-router-dom'
import { Mail, Lock, Eye, EyeOff, AlertCircle, RefreshCw, CheckCircle } from 'lucide-react'
import { useAuthStore } from '../../stores/authStore'
import { Button } from '../../components/ui/Button'
import { Input } from '../../components/ui/Input'
import { Checkbox } from '../../components/ui/Checkbox'

interface ApiError extends Error {
  code?: string
  details?: Record<string, unknown>
}

const LoginPage: React.FC = () => {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [rememberMe, setRememberMe] = useState(false)
  const [errors, setErrors] = useState<{ email?: string; password?: string }>({})
  const [resendSuccess, setResendSuccess] = useState(false)
  const [resendLoading, setResendLoading] = useState(false)

  const { login, resendConfirmation, isLoading, error, setError } = useAuthStore()
  const navigate = useNavigate()
  const location = useLocation()

  const from = (location.state as { from?: { pathname: string } })?.from?.pathname || '/dashboard'

  // Check if the current error is an email not confirmed error
  const isEmailNotConfirmed = (error as string | undefined)?.toLowerCase().includes('email not verified') ||
    (error as string | undefined)?.toLowerCase().includes('email_not_confirmed')

  const validateForm = () => {
    const newErrors: { email?: string; password?: string } = {}

    if (!email) {
      newErrors.email = 'Email is required'
    } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
      newErrors.email = 'Please enter a valid email'
    }

    if (!password) {
      newErrors.password = 'Password is required'
    } else if (password.length < 6) {
      newErrors.password = 'Password must be at least 6 characters'
    }

    setErrors(newErrors)
    return Object.keys(newErrors).length === 0
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    setResendSuccess(false)

    if (!validateForm()) return

    try {
      await login(email, password)
      navigate(from, { replace: true })
    } catch (err) {
      // Error is set in the store
      // Check if we need to handle email not confirmed
      const apiError = err as ApiError
      if (apiError.code === 'EMAIL_NOT_CONFIRMED') {
        // Error message already set by store, UI will show resend option
      }
    }
  }

  const handleResendConfirmation = async () => {
    if (!email) return
    setResendLoading(true)
    setResendSuccess(false)

    try {
      await resendConfirmation(email)
      setResendSuccess(true)
    } catch {
      // Error is set in the store
    } finally {
      setResendLoading(false)
    }
  }

  return (
    <div className="w-full max-w-md mx-auto">
      <div className="text-center mb-8">
        <h1 className="text-2xl font-bold text-neutral-800 dark:text-neutral-100 mb-2">
          Welcome back
        </h1>
        <p className="text-neutral-500 dark:text-neutral-400">
          Sign in to your account to continue
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-5">
        {resendSuccess && (
          <div className="p-3 rounded-xl bg-success-50 dark:bg-success-900/20 border border-success-200 dark:border-success-800 flex items-center gap-2">
            <CheckCircle className="h-5 w-5 text-success-600 dark:text-success-400 flex-shrink-0" />
            <p className="text-sm text-success-700 dark:text-success-300">
              Confirmation email sent! Please check your inbox.
            </p>
          </div>
        )}

        {error && (
          <div className={`p-4 rounded-xl border ${isEmailNotConfirmed
            ? 'bg-warning-50 dark:bg-warning-900/20 border-warning-200 dark:border-warning-800'
            : 'bg-error-50 dark:bg-error-900/20 border-error-200 dark:border-error-800'
            }`}>
            <div className="flex items-start gap-3">
              <AlertCircle className={`h-5 w-5 flex-shrink-0 mt-0.5 ${isEmailNotConfirmed
                ? 'text-warning-600 dark:text-warning-400'
                : 'text-error-600 dark:text-error-400'
                }`} />
              <div className="flex-1">
                <p className={`text-sm ${isEmailNotConfirmed
                  ? 'text-warning-800 dark:text-warning-200'
                  : 'text-error-600 dark:text-error-400'
                  }`}>
                  {error}
                </p>
                {isEmailNotConfirmed && (
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={handleResendConfirmation}
                    loading={resendLoading}
                    disabled={resendLoading || resendSuccess}
                    className="mt-3"
                  >
                    <RefreshCw className={`h-4 w-4 mr-2 ${resendLoading ? 'animate-spin' : ''}`} />
                    Resend verification email
                  </Button>
                )}
              </div>
            </div>
          </div>
        )}

        <Input
          type="email"
          label="Email"
          placeholder="you@example.com"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          error={errors.email}
          leftIcon={<Mail className="h-5 w-5" />}
          autoComplete="email"
        />

        <Input
          type={showPassword ? 'text' : 'password'}
          label="Password"
          placeholder="Enter your password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          error={errors.password}
          leftIcon={<Lock className="h-5 w-5" />}
          rightIcon={
            <button
              type="button"
              onClick={() => setShowPassword(!showPassword)}
              className="text-neutral-400 hover:text-neutral-600 dark:hover:text-neutral-300 transition-colors"
            >
              {showPassword ? <EyeOff className="h-5 w-5" /> : <Eye className="h-5 w-5" />}
            </button>
          }
          autoComplete="current-password"
        />

        <div className="flex items-center justify-between">
          <Checkbox
            label="Remember me"
            checked={rememberMe}
            onChange={setRememberMe}
          />
          <Link
            to="/forgot-password"
            className="text-sm text-primary-500 hover:text-primary-600 dark:text-primary-400 dark:hover:text-primary-300 transition-colors"
          >
            Forgot password?
          </Link>
        </div>

        <Button
          type="submit"
          variant="primary"
          size="lg"
          fullWidth
          loading={isLoading}
        >
          Sign in
        </Button>
      </form>

      <p className="mt-6 text-center text-sm text-neutral-500 dark:text-neutral-400">
        Don't have an account?{' '}
        <Link
          to="/signup"
          className="text-primary-500 hover:text-primary-600 dark:text-primary-400 dark:hover:text-primary-300 font-medium transition-colors"
        >
          Sign up
        </Link>
      </p>
    </div>
  )
}

export { LoginPage }
