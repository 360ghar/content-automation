import React from 'react'
import { cn } from '../../lib/utils'
import { Button } from '../ui/Button'

interface InlineAction {
  label: string
  onClick: () => void
  variant?: 'primary' | 'secondary' | 'outline' | 'ghost'
  icon?: React.ReactNode
  loading?: boolean
}

interface InlineActionsProps {
  actions: InlineAction[]
  className?: string
}

const InlineActions: React.FC<InlineActionsProps> = ({ actions, className }) => {
  return (
    <div className={cn('flex flex-wrap gap-2 mt-3', className)}>
      {actions.map((action, index) => (
        <Button
          key={index}
          variant={action.variant || 'outline'}
          size="sm"
          onClick={action.onClick}
          loading={action.loading}
          leftIcon={action.icon}
        >
          {action.label}
        </Button>
      ))}
    </div>
  )
}

export { InlineActions }
export type { InlineAction, InlineActionsProps }