import React, { useState } from 'react'
import { cn, getInitials } from '../../lib/utils'

export interface AvatarProps {
  src?: string
  alt?: string
  name?: string
  size?: 'xs' | 'sm' | 'md' | 'lg' | 'xl'
  status?: 'online' | 'offline' | 'away' | 'busy'
  className?: string
}

const Avatar: React.FC<AvatarProps> = ({
  src,
  alt,
  name,
  size = 'md',
  status,
  className,
}) => {
  const [imageError, setImageError] = useState(false)

  const sizes = {
    xs: 'h-6 w-6 text-xs',
    sm: 'h-8 w-8 text-xs',
    md: 'h-10 w-10 text-sm',
    lg: 'h-12 w-12 text-base',
    xl: 'h-16 w-16 text-lg',
  }

  const statusSizes = {
    xs: 'h-1.5 w-1.5',
    sm: 'h-2 w-2',
    md: 'h-2.5 w-2.5',
    lg: 'h-3 w-3',
    xl: 'h-3.5 w-3.5',
  }

  const statusColors = {
    online: 'bg-success-500',
    offline: 'bg-surface-400',
    away: 'bg-warning-500',
    busy: 'bg-error-500',
  }

  const initials = name ? getInitials(name) : '?'

  return (
    <div className={cn('relative inline-flex', className)}>
      {src && !imageError ? (
        <img
          src={src}
          alt={alt || name || 'Avatar'}
          onError={() => setImageError(true)}
          className={cn(
            'rounded-full object-cover ring-2 ring-white dark:ring-surface-900',
            sizes[size]
          )}
        />
      ) : (
        <div
          className={cn(
            'rounded-full flex items-center justify-center font-medium',
            'bg-gradient-to-br from-primary-400 to-primary-600 text-white',
            'ring-2 ring-white dark:ring-surface-900',
            sizes[size]
          )}
          aria-label={name || 'Avatar'}
        >
          {initials}
        </div>
      )}
      {status && (
        <span
          className={cn(
            'absolute bottom-0 right-0 rounded-full ring-2 ring-white dark:ring-surface-900',
            statusSizes[size],
            statusColors[status]
          )}
        />
      )}
    </div>
  )
}

const AvatarGroup: React.FC<{
  children: React.ReactNode
  max?: number
  size?: AvatarProps['size']
  className?: string
}> = ({ children, max = 4, size = 'md', className }) => {
  const childArray = React.Children.toArray(children)
  const visibleChildren = childArray.slice(0, max)
  const remainingCount = childArray.length - max

  const overlapStyles = {
    xs: '-ml-1.5',
    sm: '-ml-2',
    md: '-ml-2.5',
    lg: '-ml-3',
    xl: '-ml-4',
  }

  const remainingSizes = {
    xs: 'h-6 w-6 text-xs',
    sm: 'h-8 w-8 text-xs',
    md: 'h-10 w-10 text-sm',
    lg: 'h-12 w-12 text-base',
    xl: 'h-16 w-16 text-lg',
  }

  return (
    <div className={cn('flex items-center', className)}>
      {visibleChildren.map((child, index) => (
        <div key={index} className={cn(index > 0 && overlapStyles[size])}>
          {child}
        </div>
      ))}
      {remainingCount > 0 && (
        <div
          className={cn(
            'rounded-full flex items-center justify-center font-medium',
            'bg-surface-200 dark:bg-surface-700 text-surface-600 dark:text-surface-300',
            'ring-2 ring-white dark:ring-surface-900',
            remainingSizes[size],
            overlapStyles[size]
          )}
        >
          +{remainingCount}
        </div>
      )}
    </div>
  )
}

export { Avatar, AvatarGroup }
