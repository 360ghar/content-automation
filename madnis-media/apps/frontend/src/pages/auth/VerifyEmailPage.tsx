import { useState, useEffect } from 'react'
import { Link, useSearchParams, useNavigate } from 'react-router-dom'
import { CheckCircle, XCircle, Loader2, ArrowRight } from 'lucide-react'

type VerificationStatus = 'loading' | 'success' | 'error'

const VerifyEmailPage: React.FC = () => {
  const [searchParams] = useSearchParams()
  const navigate = useNavigate()
  const [status, setStatus] = useState<VerificationStatus>('loading')
  const [message, setMessage] = useState('Verifying your email...')

  const token = searchParams.get('token')
  const email = searchParams.get('email')

  useEffect(() => {
    // In a real implementation, you might want to verify the token with your backend
    // For Supabase Auth, the email verification is handled automatically when the user
    // clicks the link. This page serves as a confirmation/success screen.

    // Simulate verification delay
    const timer = setTimeout(() => {
      if (token) {
        setStatus('success')
        setMessage('Your email has been verified successfully!')

        // Auto-redirect to login after 3 seconds
        setTimeout(() => {
          navigate('/login')
        }, 3000)
      } else {
        setStatus('error')
        setMessage('Invalid or missing verification token. Please request a new verification email.')
      }
    }, 1500)

    return () => clearTimeout(timer)
  }, [token, navigate])

  const renderContent = () => {
    switch (status) {
      case 'loading':
        return (
          <div className="text-center">
            <div className="mx-auto w-16 h-16 rounded-full bg-primary-100 dark:bg-primary-900/30 flex items-center justify-center mb-6">
              <Loader2 className="h-8 w-8 text-primary-600 dark:text-primary-400 animate-spin" />
            </div>
            <h1 className="text-2xl font-bold text-neutral-800 dark:text-neutral-100 mb-2">
              Verifying your email
            </h1>
            <p className="text-neutral-500 dark:text-neutral-400">
              {message}
            </p>
          </div>
        )

      case 'success':
        return (
          <div className="text-center">
            <div className="mx-auto w-16 h-16 rounded-full bg-success-100 dark:bg-success-900/30 flex items-center justify-center mb-6">
              <CheckCircle className="h-8 w-8 text-success-600 dark:text-success-400" />
            </div>
            <h1 className="text-2xl font-bold text-neutral-800 dark:text-neutral-100 mb-2">
              Email verified!
            </h1>
            <p className="text-neutral-500 dark:text-neutral-400 mb-6">
              {message}
            </p>
            <p className="text-sm text-neutral-400 dark:text-neutral-500 mb-8">
              Redirecting you to login in a few seconds...
            </p>
            <Link
              to="/login"
              className="inline-flex items-center gap-2 px-6 py-3 bg-primary-500 hover:bg-primary-600 text-white font-medium rounded-xl transition-colors"
            >
              Go to login
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
        )

      case 'error':
        return (
          <div className="text-center">
            <div className="mx-auto w-16 h-16 rounded-full bg-error-100 dark:bg-error-900/30 flex items-center justify-center mb-6">
              <XCircle className="h-8 w-8 text-error-600 dark:text-error-400" />
            </div>
            <h1 className="text-2xl font-bold text-neutral-800 dark:text-neutral-100 mb-2">
              Verification failed
            </h1>
            <p className="text-neutral-500 dark:text-neutral-400 mb-6">
              {message}
            </p>
            {email && (
              <p className="text-sm text-neutral-500 dark:text-neutral-400 mb-8">
                For: <span className="font-medium">{email}</span>
              </p>
            )}
            <div className="space-y-3">
              <Link
                to="/email-verification-sent"
                state={{ email }}
                className="inline-flex items-center gap-2 px-6 py-3 bg-primary-500 hover:bg-primary-600 text-white font-medium rounded-xl transition-colors w-full justify-center"
              >
                Resend verification email
              </Link>
              <Link
                to="/login"
                className="inline-flex items-center gap-2 text-sm text-primary-500 hover:text-primary-600 dark:text-primary-400 dark:hover:text-primary-300 font-medium transition-colors"
              >
                Back to login
              </Link>
            </div>
          </div>
        )
    }
  }

  return (
    <div className="w-full max-w-md mx-auto">
      {renderContent()}
    </div>
  )
}

export { VerifyEmailPage }
