import React, { Component, ErrorInfo, ReactNode } from 'react'
import { AlertTriangle, RefreshCw, Home } from 'lucide-react'
import { Button } from './ui/Button'

interface ErrorBoundaryProps {
  children: ReactNode
  fallback?: ReactNode
  onReset?: () => void
}

interface ErrorBoundaryState {
  hasError: boolean
  error: Error | null
  errorInfo: ErrorInfo | null
}

class ErrorBoundary extends Component<ErrorBoundaryProps, ErrorBoundaryState> {
  constructor(props: ErrorBoundaryProps) {
    super(props)
    this.state = {
      hasError: false,
      error: null,
      errorInfo: null,
    }
  }

  static getDerivedStateFromError(error: Error): Partial<ErrorBoundaryState> {
    return { hasError: true, error }
  }

  componentDidCatch(error: Error, errorInfo: ErrorInfo) {
    this.setState({ errorInfo })
    
    console.error('ErrorBoundary caught an error:', error, errorInfo)
  }

  handleReset = () => {
    const { onReset } = this.props
    this.setState({
      hasError: false,
      error: null,
      errorInfo: null,
    })
    onReset?.()
  }

  handleGoHome = () => {
    window.location.href = '/'
  }

  private isDev = import.meta.env.DEV

  render() {
    const { hasError, error } = this.state
    const { children, fallback } = this.props

    if (hasError) {
      if (fallback) {
        return fallback
      }

      return (
        <div className="min-h-screen flex items-center justify-center bg-neutral-50 dark:bg-dark-bg p-4">
          <div className="max-w-md w-full">
            <div className="text-center mb-6">
              <div className="inline-flex items-center justify-center w-16 h-16 rounded-full bg-error-100 dark:bg-error-900/30 mb-4">
                <AlertTriangle className="w-8 h-8 text-error-500" />
              </div>
              <h1 className="text-2xl font-bold text-neutral-800 dark:text-neutral-100 mb-2">
                Something went wrong
              </h1>
              <p className="text-neutral-500 dark:text-neutral-400">
                We encountered an unexpected error. Please try again.
              </p>
            </div>

            {this.isDev && error && (
              <div className="mb-6 p-4 rounded-lg bg-neutral-100 dark:bg-neutral-800 overflow-auto">
                <p className="text-sm font-mono text-error-600 dark:text-error-400 whitespace-pre-wrap">
                  {error.message}
                </p>
              </div>
            )}

            <div className="flex flex-col sm:flex-row gap-3 justify-center">
              <Button
                variant="primary"
                onClick={this.handleReset}
                leftIcon={<RefreshCw className="w-4 h-4" />}
              >
                Try Again
              </Button>
              <Button
                variant="secondary"
                onClick={this.handleGoHome}
                leftIcon={<Home className="w-4 h-4" />}
              >
                Go Home
              </Button>
            </div>
          </div>
        </div>
      )
    }

    return children
  }
}

interface ErrorFallbackProps {
  error?: Error
  resetError?: () => void
  title?: string
  message?: string
}

const ErrorFallback: React.FC<ErrorFallbackProps> = ({
  error,
  resetError,
  title = 'Something went wrong',
  message = 'We encountered an unexpected error.',
}) => {
  const isDev = import.meta.env.DEV
  
  return (
    <div className="flex flex-col items-center justify-center p-8 text-center">
      <div className="inline-flex items-center justify-center w-12 h-12 rounded-full bg-error-100 dark:bg-error-900/30 mb-4">
        <AlertTriangle className="w-6 h-6 text-error-500" />
      </div>
      <h3 className="text-lg font-semibold text-neutral-800 dark:text-neutral-100 mb-1">
        {title}
      </h3>
      <p className="text-sm text-neutral-500 dark:text-neutral-400 mb-4">
        {message}
      </p>
      {error && isDev && (
        <p className="text-xs text-error-500 mb-4 max-w-md truncate">
          {error.message}
        </p>
      )}
      {resetError && (
        <Button
          variant="primary"
          size="sm"
          onClick={resetError}
          leftIcon={<RefreshCw className="w-4 h-4" />}
        >
          Try Again
        </Button>
      )}
    </div>
  )
}

export { ErrorBoundary, ErrorFallback }
