import React from 'react'
import { cn } from '../../lib/utils'

export interface CardProps {
  children: React.ReactNode
  className?: string
  hover?: boolean
  clickable?: boolean
  onClick?: () => void
  padding?: 'none' | 'sm' | 'md' | 'lg'
}

export interface CardHeaderProps {
  children?: React.ReactNode
  className?: string
  title?: string
  subtitle?: string
  action?: React.ReactNode
}

export interface CardBodyProps {
  children: React.ReactNode
  className?: string
}

export interface CardFooterProps {
  children: React.ReactNode
  className?: string
}

const Card: React.FC<CardProps> = ({
  children,
  className,
  hover = false,
  clickable = false,
  onClick,
  padding = 'md',
}) => {
  const paddingStyles = {
    none: '',
    sm: 'p-3',
    md: 'p-4',
    lg: 'p-6',
  }

  return (
    <div
      onClick={clickable ? onClick : undefined}
      className={cn(
        'rounded-2xl bg-white dark:bg-surface-900 border border-surface-200 dark:border-surface-800',
        'shadow-soft transition-all duration-200 ease-smooth',
        paddingStyles[padding],
        hover && 'hover:shadow-soft-lg hover:border-surface-300 dark:hover:border-surface-700',
        clickable && 'cursor-pointer hover:shadow-soft-lg hover:border-primary-300 dark:hover:border-primary-700 hover:scale-[1.01]',
        className
      )}
      role={clickable ? 'button' : undefined}
      tabIndex={clickable ? 0 : undefined}
    >
      {children}
    </div>
  )
}

const CardHeader: React.FC<CardHeaderProps> = ({ children, className, title, subtitle, action }) => {
  if (title || subtitle) {
    return (
      <div className={cn('flex items-start justify-between mb-4', className)}>
        <div>
          {title && (
            <h3 className="text-lg font-semibold text-surface-900 dark:text-surface-100">
              {title}
            </h3>
          )}
          {subtitle && (
            <p className="text-sm text-surface-500 dark:text-surface-400 mt-0.5">{subtitle}</p>
          )}
        </div>
        {action && <div>{action}</div>}
      </div>
    )
  }

  return <div className={cn('mb-4', className)}>{children}</div>
}

const CardBody: React.FC<CardBodyProps> = ({ children, className }) => {
  return <div className={cn('', className)}>{children}</div>
}

const CardFooter: React.FC<CardFooterProps> = ({ children, className }) => {
  return (
    <div
      className={cn(
        'mt-4 pt-4 border-t border-surface-200 dark:border-surface-800 flex items-center gap-3',
        className
      )}
    >
      {children}
    </div>
  )
}

export { Card, CardHeader, CardBody, CardFooter }
