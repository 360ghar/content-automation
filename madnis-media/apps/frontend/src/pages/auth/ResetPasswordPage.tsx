import { useState, useEffect } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { Lock, Eye, EyeOff, CheckCircle } from 'lucide-react'
import { useAuthStore } from '../../stores/authStore'
import { authService } from '../../services/authService'
import { supabase } from '../../lib/supabase'
import { Button } from '../../components/ui/Button'
import { Input } from '../../components/ui/Input'

const ResetPasswordPage: React.FC = () => {
  const [password, setPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [showConfirmPassword, setShowConfirmPassword] = useState(false)
  const [errors, setErrors] = useState<{ password?: string; confirmPassword?: string }>()
  const [success, setSuccess] = useState(false)
  const [sessionReady, setSessionReady] = useState(false)
  const [sessionError, setSessionError] = useState<string | null>(null)

  const { isLoading, error, setError, setErrorCode, setLoading } = useAuthStore()
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()

  useEffect(() => {
    const code = searchParams.get('code')
    if (code) {
      // PKCE flow: exchange the code for a session
      supabase.auth.exchangeCodeForSession(code).then(({ error }) => {
        if (error) {
          setSessionError(error.message || 'Failed to establish session. Please request a new password reset link.')
        } else {
          setSessionReady(true)
        }
      })
    } else {
      // Implicit flow or already authenticated via hash fragment
      supabase.auth.getSession().then(({ data: { session } }) => {
        if (session) {
          setSessionReady(true)
        } else {
          setSessionError('No active session found. Please request a new password reset link.')
        }
      })
    }
  }, [searchParams, navigate])

  const validateForm = () => {
    const newErrors: typeof errors = {}

    if (!password) {
      newErrors.password = 'Password is required'
    } else if (password.length < 8) {
      newErrors.password = 'Password must be at least 8 characters'
    }

    if (!confirmPassword) {
      newErrors.confirmPassword = 'Please confirm your password'
    } else if (password !== confirmPassword) {
      newErrors.confirmPassword = 'Passwords do not match'
    }

    setErrors(newErrors)
    return Object.keys(newErrors).length === 0
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    setErrorCode(null)

    if (!validateForm()) return

    try {
      setLoading(true)
      await authService.updatePassword(password)
      setSuccess(true)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to reset password')
    } finally {
      setLoading(false)
    }
  }

  if (!sessionReady) {
    if (sessionError) {
      return (
        <div className="w-full max-w-md mx-auto text-center">
          <div className="mb-8 text-center">
            <h1 className="text-2xl font-bold text-neutral-800 dark:text-neutral-100 mb-2">
              Session expired
            </h1>
            <p className="text-neutral-500 dark:text-neutral-400">
              {sessionError}
            </p>
          </div>
          <Link to="/forgot-password">
            <Button variant="primary" size="lg">
              Request new link
            </Button>
          </Link>
        </div>
      )
    }
    return null
  }

  if (success) {
    return (
      <div className="w-full max-w-md mx-auto text-center">
        <div className="inline-flex items-center justify-center h-16 w-16 rounded-full bg-success-100 dark:bg-success-900/20 mb-6">
          <CheckCircle className="h-8 w-8 text-success-500" />
        </div>
        <h1 className="text-2xl font-bold text-neutral-800 dark:text-neutral-100 mb-2">
          Password reset successful
        </h1>
        <p className="text-neutral-500 dark:text-neutral-400 mb-6">
          Your password has been updated. You can now sign in with your new password.
        </p>
        <Link to="/login">
          <Button variant="primary" size="lg">
            Sign in
          </Button>
        </Link>
      </div>
    )
  }

  return (
    <div className="w-full max-w-md mx-auto">
      <div className="mb-8 text-center">
        <h1 className="text-2xl font-bold text-neutral-800 dark:text-neutral-100 mb-2">
          Set new password
        </h1>
        <p className="text-neutral-500 dark:text-neutral-400">
          Enter a new password for your account
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-5">
        {error && (
          <div className="p-3 rounded-xl bg-error-50 dark:bg-error-900/20 border border-error-200 dark:border-error-800">
            <p className="text-sm text-error-600 dark:text-error-400">{error}</p>
          </div>
        )}

        <Input
          type={showPassword ? 'text' : 'password'}
          label="New password"
          placeholder="Enter a strong password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          error={errors?.password}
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
          autoComplete="new-password"
        />

        <Input
          type={showConfirmPassword ? 'text' : 'password'}
          label="Confirm new password"
          placeholder="Confirm your new password"
          value={confirmPassword}
          onChange={(e) => setConfirmPassword(e.target.value)}
          error={errors?.confirmPassword}
          leftIcon={<Lock className="h-5 w-5" />}
          rightIcon={
            <button
              type="button"
              onClick={() => setShowConfirmPassword(!showConfirmPassword)}
              className="text-neutral-400 hover:text-neutral-600 dark:hover:text-neutral-300 transition-colors"
            >
              {showConfirmPassword ? <EyeOff className="h-5 w-5" /> : <Eye className="h-5 w-5" />}
            </button>
          }
          autoComplete="new-password"
        />

        <Button
          type="submit"
          variant="primary"
          size="lg"
          fullWidth
          loading={isLoading}
        >
          Reset password
        </Button>
      </form>

      <p className="mt-6 text-center text-sm text-neutral-500 dark:text-neutral-400">
        Remember your password?{' '}
        <Link
          to="/login"
          className="text-primary-500 hover:text-primary-600 dark:text-primary-400 dark:hover:text-primary-300 font-medium transition-colors"
        >
          Sign in
        </Link>
      </p>
    </div>
  )
}

export { ResetPasswordPage }
