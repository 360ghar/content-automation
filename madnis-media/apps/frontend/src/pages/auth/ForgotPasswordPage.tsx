import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Mail, ArrowLeft, CheckCircle } from 'lucide-react'
import { useAuthStore } from '../../stores/authStore'
import { Button } from '../../components/ui/Button'
import { Input } from '../../components/ui/Input'

const ForgotPasswordPage: React.FC = () => {
  const [email, setEmail] = useState('')
  const [validationError, setValidationError] = useState<string>()
  const [submitted, setSubmitted] = useState(false)

  const { resetPassword, isLoading, error, clearError } = useAuthStore()

  const validateForm = () => {
    if (!email) {
      setValidationError('Email is required')
      clearError()
      return false
    }
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
      setValidationError('Please enter a valid email')
      clearError()
      return false
    }
    setValidationError(undefined)
    clearError()
    return true
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    clearError()

    if (!validateForm()) return

    try {
      await resetPassword(email)
      setSubmitted(true)
    } catch {
      // Error state is handled in the auth store.
    }
  }

  if (submitted) {
    return (
      <div className="w-full max-w-md mx-auto text-center">
        <div className="inline-flex items-center justify-center h-16 w-16 rounded-full bg-success-100 dark:bg-success-900/20 mb-6">
          <CheckCircle className="h-8 w-8 text-success-500" />
        </div>
        <h1 className="text-2xl font-bold text-neutral-800 dark:text-neutral-100 mb-2">
          Check your email
        </h1>
        <p className="text-neutral-500 dark:text-neutral-400 mb-6">
          We've sent password reset instructions to{' '}
          <span className="font-medium text-neutral-700 dark:text-neutral-300">{email}</span>
        </p>
        <p className="text-sm text-neutral-500 dark:text-neutral-400">
          Didn't receive the email? Check your spam folder or{' '}
          <button
            onClick={() => setSubmitted(false)}
            className="text-primary-500 hover:text-primary-600 dark:text-primary-400 font-medium"
          >
            try again
          </button>
        </p>
        <Link
          to="/login"
          className="inline-flex items-center gap-2 mt-6 text-sm text-primary-500 hover:text-primary-600 dark:text-primary-400 font-medium"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to login
        </Link>
      </div>
    )
  }

  return (
    <div className="w-full max-w-md mx-auto">
      <Link
        to="/login"
        className="inline-flex items-center gap-2 text-sm text-neutral-500 dark:text-neutral-400 hover:text-neutral-700 dark:hover:text-neutral-300 mb-8 transition-colors"
      >
        <ArrowLeft className="h-4 w-4" />
        Back to login
      </Link>

      <div className="mb-8">
        <h1 className="text-2xl font-bold text-neutral-800 dark:text-neutral-100 mb-2">
          Reset your password
        </h1>
        <p className="text-neutral-500 dark:text-neutral-400">
          Enter your email address and we'll send you instructions to reset your password
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-5">
        {(validationError || error) && (
          <div className="p-3 rounded-xl bg-error-50 dark:bg-error-900/20 border border-error-200 dark:border-error-800">
            <p className="text-sm text-error-600 dark:text-error-400">
              {validationError || error}
            </p>
          </div>
        )}

        <Input
          type="email"
          label="Email address"
          placeholder="you@example.com"
          value={email}
          onChange={(e) => {
            setEmail(e.target.value)
            setValidationError(undefined)
            clearError()
          }}
          error={validationError}
          leftIcon={<Mail className="h-5 w-5" />}
          autoComplete="email"
        />

        <Button
          type="submit"
          variant="primary"
          size="lg"
          fullWidth
          loading={isLoading}
        >
          Send reset instructions
        </Button>
      </form>
    </div>
  )
}

export { ForgotPasswordPage }
