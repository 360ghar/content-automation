import React from 'react'
import { MessageSquare, Eye, Activity } from 'lucide-react'
import { cn } from '@/lib/utils'

export type ProjectMode = 'chat' | 'review' | 'monitor'

interface ModeSwitcherProps {
  value: ProjectMode
  onChange: (mode: ProjectMode) => void
  className?: string
}

const MODES: Array<{ value: ProjectMode; label: string; icon: React.ElementType }> = [
  { value: 'chat', label: 'Chat', icon: MessageSquare },
  { value: 'review', label: 'Review', icon: Eye },
  { value: 'monitor', label: 'Monitor', icon: Activity },
]

export const ModeSwitcher: React.FC<ModeSwitcherProps> = ({ value, onChange, className }) => {
  return (
    <div className={cn('inline-flex flex-wrap rounded-lg bg-surface-100 p-1 dark:bg-surface-800', className)}>
      {MODES.map((mode) => {
        const Icon = mode.icon
        const isActive = value === mode.value
        return (
          <button
            key={mode.value}
            type="button"
            onClick={() => onChange(mode.value)}
            className={cn(
              'inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-sm font-medium transition-all',
              isActive
                ? 'bg-white text-surface-900 shadow-sm dark:bg-surface-700 dark:text-surface-100'
                : 'text-surface-600 hover:text-surface-900 dark:text-surface-400 dark:hover:text-surface-100'
            )}
          >
            <Icon className="h-3.5 w-3.5" />
            <span className="hidden sm:inline">{mode.label}</span>
          </button>
        )
      })}
    </div>
  )
}
