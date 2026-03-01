import React from 'react'
import { cn } from '../../lib/utils'

export interface SpinnerProps {
  size?: 'sm' | 'md' | 'lg'
  variant?: 'primary' | 'white' | 'current'
  className?: string
}

const Spinner: React.FC<SpinnerProps> = ({ size = 'md', variant = 'primary', className }) => {
  const sizes = {
    sm: 'h-4 w-4',
    md: 'h-6 w-6',
    lg: 'h-8 w-8',
  }

  const variants = {
    primary: 'text-primary-500',
    white: 'text-white',
    current: 'text-current',
  }

  return (
    <svg
      className={cn('animate-spin', sizes[size], variants[variant], className)}
      xmlns="http://www.w3.org/2000/svg"
      fill="none"
      viewBox="0 0 24 24"
      aria-label="Loading"
    >
      <circle
        className="opacity-25"
        cx="12"
        cy="12"
        r="10"
        stroke="currentColor"
        strokeWidth="4"
      />
      <path
        className="opacity-75"
        fill="currentColor"
        d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"
      />
    </svg>
  )
}

const LoadingOverlay: React.FC<{ children?: React.ReactNode; className?: string }> = ({
  children,
  className,
}) => (
  <div
    className={cn(
      'absolute inset-0 flex flex-col items-center justify-center gap-3',
      'bg-white/80 dark:bg-surface-900/80 backdrop-blur-sm',
      'rounded-xl z-10',
      className
    )}
  >
    <Spinner size="lg" />
    {children && <p className="text-sm text-surface-500 dark:text-surface-400">{children}</p>}
  </div>
)

export { Spinner, LoadingOverlay }
