import React from 'react'
import { cn } from '../../lib/utils'
import { Check, Clock, AlertCircle, Loader2, type LucideIcon } from 'lucide-react'

export type AssetStatus = 'pending' | 'approved' | 'generating' | 'failed'

interface AssetStatusBadgeProps {
  status: AssetStatus
  size?: 'sm' | 'md' | 'lg'
  showLabel?: boolean
  className?: string
}

const AssetStatusBadge: React.FC<AssetStatusBadgeProps> = ({
  status,
  size = 'md',
  showLabel = true,
  className,
}) => {
  const config: Record<AssetStatus, { bg: string; text: string; icon: LucideIcon; label: string; animate?: boolean }> = {
    pending: {
      bg: 'bg-warning-100 dark:bg-warning-900/30',
      text: 'text-warning-700 dark:text-warning-400',
      icon: Clock,
      label: 'Pending',
    },
    approved: {
      bg: 'bg-success-100 dark:bg-success-900/30',
      text: 'text-success-700 dark:text-success-400',
      icon: Check,
      label: 'Approved',
    },
    generating: {
      bg: 'bg-primary-100 dark:bg-primary-900/30',
      text: 'text-primary-700 dark:text-primary-400',
      icon: Loader2,
      label: 'Generating',
      animate: true,
    },
    failed: {
      bg: 'bg-error-100 dark:bg-error-900/30',
      text: 'text-error-700 dark:text-error-400',
      icon: AlertCircle,
      label: 'Failed',
    },
  }

  const sizes = {
    sm: {
      container: 'px-2 py-0.5 text-xs gap-1',
      icon: 'h-3 w-3',
    },
    md: {
      container: 'px-2.5 py-1 text-xs gap-1.5',
      icon: 'h-3.5 w-3.5',
    },
    lg: {
      container: 'px-3 py-1.5 text-sm gap-2',
      icon: 'h-4 w-4',
    },
  }

  const { bg, text, icon: Icon, label, animate } = config[status]

  return (
    <span
      className={cn(
        'inline-flex items-center font-medium rounded-full transition-all duration-200',
        bg,
        text,
        sizes[size].container,
        className
      )}
    >
      <Icon
        className={cn(
          sizes[size].icon,
          animate && 'animate-spin'
        )}
      />
      {showLabel && label}
    </span>
  )
}

interface AssetStatusDotProps {
  status: AssetStatus
  size?: 'sm' | 'md' | 'lg'
  pulse?: boolean
  className?: string
}

const AssetStatusDot: React.FC<AssetStatusDotProps> = ({
  status,
  size = 'md',
  pulse = false,
  className,
}) => {
  const colors = {
    pending: 'bg-warning-500',
    approved: 'bg-success-500',
    generating: 'bg-primary-500',
    failed: 'bg-error-500',
  }

  const sizes = {
    sm: 'h-2 w-2',
    md: 'h-2.5 w-2.5',
    lg: 'h-3 w-3',
  }

  return (
    <span className={cn('relative inline-flex', className)}>
      <span
        className={cn(
          'rounded-full',
          colors[status],
          sizes[size]
        )}
      />
      {pulse && status === 'generating' && (
        <span
          className={cn(
            'absolute inset-0 rounded-full animate-ping',
            colors[status],
            'opacity-75'
          )}
        />
      )}
    </span>
  )
}

interface AssetStatusIconProps {
  status: AssetStatus
  size?: 'sm' | 'md' | 'lg'
  className?: string
}

const AssetStatusIcon: React.FC<AssetStatusIconProps> = ({
  status,
  size = 'md',
  className,
}) => {
  const config: Record<AssetStatus, { icon: LucideIcon; color: string; animate?: boolean }> = {
    pending: { icon: Clock, color: 'text-warning-500' },
    approved: { icon: Check, color: 'text-success-500' },
    generating: { icon: Loader2, color: 'text-primary-500', animate: true },
    failed: { icon: AlertCircle, color: 'text-error-500' },
  }

  const sizes = {
    sm: 'h-4 w-4',
    md: 'h-5 w-5',
    lg: 'h-6 w-6',
  }

  const { icon: Icon, color, animate } = config[status]

  return (
    <Icon
      className={cn(
        sizes[size],
        color,
        animate && 'animate-spin',
        className
      )}
    />
  )
}

export { AssetStatusBadge, AssetStatusDot, AssetStatusIcon }
export type { AssetStatusBadgeProps, AssetStatusDotProps, AssetStatusIconProps }