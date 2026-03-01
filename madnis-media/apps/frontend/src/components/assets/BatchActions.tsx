import React from 'react'
import { cn } from '../../lib/utils'
import { Button } from '../ui/Button'
import { Check, RefreshCcw, X } from 'lucide-react'

interface BatchActionsProps {
  selectedCount: number
  onApproveSelected: () => void
  onRegenerateSelected: () => void
  onDeselectAll: () => void
  className?: string
}

const BatchActions: React.FC<BatchActionsProps> = ({
  selectedCount,
  onApproveSelected,
  onRegenerateSelected,
  onDeselectAll,
  className,
}) => {
  return (
    <div
      className={cn(
        'flex items-center justify-between px-4 py-3',
        'bg-primary-50 dark:bg-primary-900/20 rounded-xl',
        'border border-primary-200 dark:border-primary-800',
        className
      )}
    >
      <div className="flex items-center gap-3">
        <div className="flex items-center justify-center w-8 h-8 rounded-full bg-primary-500 text-white">
          <span className="text-sm font-medium">{selectedCount}</span>
        </div>
        <span className="text-sm font-medium text-primary-700 dark:text-primary-300">
          {selectedCount === 1 ? '1 asset selected' : `${selectedCount} assets selected`}
        </span>
        <Button
          variant="ghost"
          size="sm"
          onClick={onDeselectAll}
          leftIcon={<X className="h-4 w-4" />}
          className="text-primary-600 hover:text-primary-700 hover:bg-primary-100 dark:text-primary-400 dark:hover:bg-primary-900/30"
        >
          Deselect all
        </Button>
      </div>

      <div className="flex items-center gap-2">
        <Button
          variant="outline"
          size="sm"
          onClick={onApproveSelected}
          leftIcon={<Check className="h-4 w-4" />}
          className="border-primary-300 text-primary-700 hover:bg-primary-100 dark:border-primary-700 dark:text-primary-300 dark:hover:bg-primary-900/30"
        >
          Approve Selected
        </Button>
        <Button
          variant="outline"
          size="sm"
          onClick={onRegenerateSelected}
          leftIcon={<RefreshCcw className="h-4 w-4" />}
          className="border-primary-300 text-primary-700 hover:bg-primary-100 dark:border-primary-700 dark:text-primary-300 dark:hover:bg-primary-900/30"
        >
          Regenerate Selected
        </Button>
      </div>
    </div>
  )
}

interface FloatingBatchActionsProps {
  selectedCount: number
  onApproveSelected: () => void
  onRegenerateSelected: () => void
  onDeselectAll: () => void
  className?: string
}

const FloatingBatchActions: React.FC<FloatingBatchActionsProps> = ({
  selectedCount,
  onApproveSelected,
  onRegenerateSelected,
  onDeselectAll,
  className,
}) => {
  if (selectedCount === 0) return null

  return (
    <div
      className={cn(
        'fixed bottom-6 left-1/2 -translate-x-1/2 z-40',
        'flex items-center gap-4 px-6 py-3',
        'bg-white dark:bg-surface-800 rounded-2xl shadow-xl',
        'border border-surface-200 dark:border-surface-700',
        'animate-bounce-in',
        className
      )}
    >
      <div className="flex items-center gap-3">
        <div className="flex items-center justify-center w-8 h-8 rounded-full bg-primary-500 text-white">
          <span className="text-sm font-medium">{selectedCount}</span>
        </div>
        <span className="text-sm font-medium text-surface-700 dark:text-surface-200">
          {selectedCount === 1 ? '1 asset' : `${selectedCount} assets`} selected
        </span>
      </div>

      <div className="w-px h-6 bg-surface-200 dark:bg-surface-700" />

      <div className="flex items-center gap-2">
        <Button
          variant="primary"
          size="sm"
          onClick={onApproveSelected}
          leftIcon={<Check className="h-4 w-4" />}
        >
          Approve
        </Button>
        <Button
          variant="outline"
          size="sm"
          onClick={onRegenerateSelected}
          leftIcon={<RefreshCcw className="h-4 w-4" />}
        >
          Regenerate
        </Button>
        <Button
          variant="ghost"
          size="sm"
          onClick={onDeselectAll}
          className="text-surface-500"
        >
          <X className="h-4 w-4" />
        </Button>
      </div>
    </div>
  )
}

export { BatchActions, FloatingBatchActions }
export type { BatchActionsProps, FloatingBatchActionsProps }