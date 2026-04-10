import { useState, useEffect } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { Mail, ArrowLeft, RefreshCw, CheckCircle } from 'lucide-react'
import { useAuthStore } from '../../stores/authStore'
import { Button } from '../../components/ui/Button'
import { resolveVerificationEmail } from '../../auth/authRoutingState'

const EmailVerificationSentPage: React.FC = () => {
  const location = useLocation()
  const navigate = useNavigate()
  const { resendConfirmation, isLoading, error, clearError, pendingVerificationEmail } =
    useAuthStore()

  const routeState = location.state as { email?: unknown } | null
  const email = resolveVerificationEmail({
    pendingVerificationEmail,
    routeStateEmail: routeState?.email,
  })
  const [resendSuccess, setResendSuccess] = useState(false)
  const [countdown, setCountdown] = useState(0)

  // Redirect if no email can be recovered from auth flow state.
  useEffect(() => {
    if (!email) {
      navigate('/signup')
    }
  }, [email, navigate])

  // Countdown timer for resend button
  useEffect(() => {
    if (countdown > 0) {
      const timer = setTimeout(() => setCountdown(countdown - 1), 1000)
      return () => clearTimeout(timer)
    }
  }, [countdown])

  const handleResend = async () => {
    if (countdown > 0 || !email) return

    clearError()
    setResendSuccess(false)

    try {
      await resendConfirmation(email)
      setResendSuccess(true)
      setCountdown(60) // 60 second cooldown
    } catch {
      // Error is set in the store
    }
  }

  return (
    <div className="w-full max-w-md mx-auto">
      <div className="text-center">
        {/* Icon */}
        <div className="mx-auto w-16 h-16 rounded-full bg-primary-100 dark:bg-primary-900/30 flex items-center justify-center mb-6">
          <Mail className="h-8 w-8 text-primary-600 dark:text-primary-400" />
        </div>

        <h1 className="text-2xl font-bold text-neutral-800 dark:text-neutral-100 mb-2">
          Check your email
        </h1>
        <p className="text-neutral-500 dark:text-neutral-400 mb-6">
          We've sent a verification link to
        </p>

        {/* Email display */}
        <div className="inline-flex items-center gap-2 px-4 py-2 bg-neutral-100 dark:bg-neutral-800 rounded-lg mb-8">
          <Mail className="h-4 w-4 text-neutral-500" />
          <span className="font-medium text-neutral-700 dark:text-neutral-300">
            {email}
          </span>
        </div>

        {/* Success message for resend */}
        {resendSuccess && (
          <div className="mb-6 p-3 rounded-xl bg-success-50 dark:bg-success-900/20 border border-success-200 dark:border-success-800 flex items-center gap-2">
            <CheckCircle className="h-5 w-5 text-success-600 dark:text-success-400 flex-shrink-0" />
            <p className="text-sm text-success-700 dark:text-success-300">
              Confirmation email sent successfully!
            </p>
          </div>
        )}

        {/* Error message */}
        {error && (
          <div className="mb-6 p-3 rounded-xl bg-error-50 dark:bg-error-900/20 border border-error-200 dark:border-error-800">
            <p className="text-sm text-error-600 dark:text-error-400">{error}</p>
          </div>
        )}

        {/* Instructions */}
        <div className="text-left bg-neutral-50 dark:bg-neutral-800/50 rounded-xl p-5 mb-8">
          <h3 className="font-medium text-neutral-800 dark:text-neutral-200 mb-3">
            Next steps:
          </h3>
          <ol className="space-y-2 text-sm text-neutral-600 dark:text-neutral-400 list-decimal list-inside">
            <li>Open your email inbox</li>
            <li>Find the verification email from Madnis Media</li>
            <li>Click the verification link in the email</li>
            <li>Return here to log in</li>
          </ol>
        </div>

        {/* Resend section */}
        <div className="space-y-4 mb-8">
          <p className="text-sm text-neutral-500 dark:text-neutral-400">
            Didn't receive the email? Check your spam folder or:
          </p>

          <Button
            variant="outline"
            onClick={handleResend}
            loading={isLoading}
            disabled={countdown > 0 || isLoading}
            className="w-full"
          >
            <RefreshCw className={`h-4 w-4 mr-2 ${isLoading ? 'animate-spin' : ''}`} />
            {countdown > 0
              ? `Resend available in ${countdown}s`
              : 'Resend verification email'}
          </Button>
        </div>

        {/* Back to login */}
        <Link
          to="/login"
          className="inline-flex items-center gap-2 text-sm text-primary-500 hover:text-primary-600 dark:text-primary-400 dark:hover:text-primary-300 font-medium transition-colors"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to login
        </Link>
      </div>
    </div>
  )
}

export { EmailVerificationSentPage }
