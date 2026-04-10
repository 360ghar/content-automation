import React from 'react'
import { cn } from '../../lib/utils'

export interface ProgressBarProps {
  value?: number
  max?: number
  label?: string
  showValue?: boolean
  variant?: 'primary' | 'success' | 'warning' | 'error'
  size?: 'sm' | 'md' | 'lg'
  indeterminate?: boolean
  className?: string
}

const ProgressBar: React.FC<ProgressBarProps> = ({
  value = 0,
  max = 100,
  label,
  showValue = false,
  variant = 'primary',
  size = 'md',
  indeterminate = false,
  className,
}) => {
  const percentage = max === 0 ? 0 : Math.min(Math.max((value / max) * 100, 0), 100)

  const variants = {
    primary: 'bg-primary-500',
    success: 'bg-success-500',
    warning: 'bg-warning-500',
    error: 'bg-error-500',
  }

  const sizes = {
    sm: 'h-1',
    md: 'h-2',
    lg: 'h-3',
  }

  return (
    <div className={cn('w-full', className)}>
      {(label || showValue) && (
        <div className="flex items-center justify-between mb-1.5">
          {label && (
            <span className="text-sm font-medium text-surface-700 dark:text-surface-200">{label}</span>
          )}
          {showValue && !indeterminate && (
            <span className="text-sm text-surface-500 dark:text-surface-400">{Math.round(percentage)}%</span>
          )}
        </div>
      )}
      <div
        className={cn(
          'w-full rounded-full bg-surface-200 dark:bg-surface-700 overflow-hidden',
          sizes[size]
        )}
        role="progressbar"
        aria-valuenow={indeterminate ? undefined : value}
        aria-valuemin={0}
        aria-valuemax={max}
        aria-label={label}
      >
        {indeterminate ? (
          <div
            className={cn(
              'h-full w-1/3 rounded-full animate-progress',
              variants[variant]
            )}
          />
        ) : (
          <div
            className={cn(
              'h-full rounded-full transition-all duration-500 ease-smooth',
              variants[variant]
            )}
            style={{ width: `${percentage}%` }}
          />
        )}
      </div>
    </div>
  )
}

export { ProgressBar }
