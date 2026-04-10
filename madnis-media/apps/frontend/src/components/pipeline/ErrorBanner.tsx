import React from 'react'
import { cn } from '@/lib/utils'
import { Button } from '@/components/ui/Button'
import { AlertTriangle, XCircle, Info, X } from 'lucide-react'

export interface ErrorBannerProps {
  message: string
  severity: 'fatal' | 'warning' | 'info'
  onDismiss?: () => void
  onRetry?: () => void
  className?: string
}

const severityConfig = {
  fatal: {
    bg: 'bg-error-50 dark:bg-error-950/40 border-error-200 dark:border-error-800',
    text: 'text-error-800 dark:text-error-200',
    icon: XCircle,
    iconColor: 'text-error-500',
  },
  warning: {
    bg: 'bg-warning-50 dark:bg-warning-950/40 border-warning-200 dark:border-warning-800',
    text: 'text-warning-800 dark:text-warning-200',
    icon: AlertTriangle,
    iconColor: 'text-warning-500',
  },
  info: {
    bg: 'bg-primary-50 dark:bg-primary-950/40 border-primary-200 dark:border-primary-800',
    text: 'text-primary-800 dark:text-primary-200',
    icon: Info,
    iconColor: 'text-primary-500',
  },
}

export const ErrorBanner: React.FC<ErrorBannerProps> = ({
  message,
  severity,
  onDismiss,
  onRetry,
  className,
}) => {
  const config = severityConfig[severity]
  const Icon = config.icon

  return (
    <div
      className={cn(
        'flex items-center gap-3 px-4 py-3 border rounded-lg',
        config.bg,
        className
      )}
      role="alert"
    >
      <Icon className={cn('h-5 w-5 shrink-0', config.iconColor)} />
      <p className={cn('flex-1 text-sm', config.text)}>{message}</p>
      <div className="flex items-center gap-2 shrink-0">
        {onRetry && (
          <Button variant="ghost" size="sm" onClick={onRetry}>
            Retry
          </Button>
        )}
        {onDismiss && (
          <button
            onClick={onDismiss}
            className={cn(
              'p-1 rounded-md transition-colors',
              'hover:bg-black/5 dark:hover:bg-white/5',
              config.text
            )}
            aria-label="Dismiss"
          >
            <X className="h-4 w-4" />
          </button>
        )}
      </div>
    </div>
  )
}
