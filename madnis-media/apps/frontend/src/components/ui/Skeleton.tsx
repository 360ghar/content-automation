import React from 'react'
import { cn } from '../../lib/utils'

export interface SkeletonProps {
  variant?: 'text' | 'circular' | 'rectangular'
  width?: string | number
  height?: string | number
  className?: string
  animation?: 'pulse' | 'shimmer' | 'none'
  rounded?: boolean
}

const Skeleton: React.FC<SkeletonProps> = ({
  variant = 'text',
  width,
  height,
  className,
  animation = 'shimmer',
  rounded = false,
}) => {
  const baseStyles = 'bg-surface-200 dark:bg-surface-700'

  const animations = {
    pulse: 'animate-pulse-soft',
    shimmer: 'animate-shimmer bg-gradient-to-r from-surface-200 via-surface-100 to-surface-200 dark:from-surface-700 dark:via-surface-600 dark:to-surface-700 bg-[length:200%_100%]',
    none: '',
  }

  const variants = {
    text: 'h-4 w-full rounded',
    circular: 'rounded-full',
    rectangular: cn('rounded-lg', rounded && 'rounded-xl'),
  }

  const style: React.CSSProperties = {
    width: width ? (typeof width === 'number' ? `${width}px` : width) : undefined,
    height: height ? (typeof height === 'number' ? `${height}px` : height) : variant === 'circular' ? width : undefined,
  }

  return (
    <div
      className={cn(
        baseStyles,
        animations[animation],
        variants[variant],
        variant === 'circular' && 'aspect-square',
        className
      )}
      style={style}
      aria-hidden="true"
    />
  )
}

const SkeletonGroup: React.FC<{ count?: number; className?: string }> = ({
  count = 3,
  className,
}) => (
  <div className={cn('space-y-3', className)}>
    {Array.from({ length: count }).map((_, i) => (
      <Skeleton key={i} variant="text" width={`${100 - i * 10}%`} />
    ))}
  </div>
)

const SkeletonCard: React.FC<{ className?: string }> = ({ className }) => (
  <div className={cn('p-4 rounded-2xl border border-surface-200 dark:border-surface-800 space-y-4', className)}>
    <div className="flex items-center gap-3">
      <Skeleton variant="circular" width={40} height={40} />
      <div className="flex-1 space-y-2">
        <Skeleton variant="text" width="60%" />
        <Skeleton variant="text" width="40%" />
      </div>
    </div>
    <SkeletonGroup count={2} />
  </div>
)

export { Skeleton, SkeletonGroup, SkeletonCard }
