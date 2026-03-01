import React from 'react'
import { cn } from '../../lib/utils'
import { Button } from '../ui/Button'
import { Badge } from '../ui/Badge'
import { AlertCircle, ChevronRight } from 'lucide-react'

interface CheckpointIndicatorProps {
  checkpointName: string
  description?: string
  onOpen: () => void
  className?: string
}

const CheckpointIndicator: React.FC<CheckpointIndicatorProps> = ({
  checkpointName,
  description,
  onOpen,
  className,
}) => {
  return (
    <div
      className={cn(
        'fixed bottom-6 left-1/2 -translate-x-1/2 z-40',
        'flex items-center gap-4 px-5 py-3',
        'bg-warning-500 dark:bg-warning-600 rounded-2xl shadow-lg',
        'border border-warning-400 dark:border-warning-500',
        'animate-bounce-in',
        className
      )}
    >
      <div className="relative">
        <AlertCircle className="h-6 w-6 text-white" />
        <span className="absolute -top-1 -right-1 w-3 h-3 bg-white rounded-full animate-ping" />
        <span className="absolute -top-1 -right-1 w-3 h-3 bg-white rounded-full" />
      </div>
      
      <div className="flex flex-col">
        <div className="flex items-center gap-2">
          <span className="font-semibold text-white">Your action required</span>
          <Badge variant="warning" size="sm" className="bg-white/20 text-white border-white/30">
            {checkpointName}
          </Badge>
        </div>
        {description && (
          <span className="text-sm text-white/80">{description}</span>
        )}
      </div>

      <Button
        variant="primary"
        size="md"
        onClick={onOpen}
        rightIcon={<ChevronRight className="h-4 w-4" />}
        className="bg-white dark:bg-dark-surface text-warning-600 dark:text-warning-400 hover:bg-warning-50 dark:hover:bg-warning-900/20 shadow-md"
      >
        Review
      </Button>
    </div>
  )
}

interface CheckpointBannerProps {
  checkpointName: string
  message: string
  onOpen: () => void
  className?: string
}

const CheckpointBanner: React.FC<CheckpointBannerProps> = ({
  checkpointName,
  message,
  onOpen,
  className,
}) => {
  return (
    <div
      className={cn(
        'w-full flex items-center justify-between px-4 py-3',
        'bg-warning-50 dark:bg-warning-900/20 border-b border-warning-200 dark:border-warning-800',
        className
      )}
    >
      <div className="flex items-center gap-3">
        <div className="relative">
          <AlertCircle className="h-5 w-5 text-warning-600 dark:text-warning-400" />
          <span className="absolute -top-0.5 -right-0.5 w-2 h-2 bg-warning-500 rounded-full animate-pulse" />
        </div>
        <div className="flex items-center gap-2">
          <Badge variant="warning" size="sm">
            {checkpointName}
          </Badge>
          <span className="text-sm text-warning-700 dark:text-warning-300">{message}</span>
        </div>
      </div>
      <Button
        variant="outline"
        size="sm"
        onClick={onOpen}
        className="border-warning-300 text-warning-700 hover:bg-warning-100 dark:border-warning-700 dark:text-warning-300 dark:hover:bg-warning-900/30"
      >
        Take Action
      </Button>
    </div>
  )
}

interface CheckpointInlineProps {
  checkpointName: string
  message: string
  onOpen: () => void
  className?: string
}

const CheckpointInline: React.FC<CheckpointInlineProps> = ({
  checkpointName,
  message,
  onOpen,
  className,
}) => {
  return (
    <div
      className={cn(
        'flex items-center gap-4 p-4 rounded-xl',
        'bg-warning-50 dark:bg-warning-900/20 border border-warning-200 dark:border-warning-800',
        className
      )}
    >
      <div className="p-2 rounded-lg bg-warning-100 dark:bg-warning-900/40">
        <AlertCircle className="h-5 w-5 text-warning-600 dark:text-warning-400" />
      </div>
      <div className="flex-1">
        <div className="flex items-center gap-2 mb-1">
          <span className="font-medium text-warning-800 dark:text-warning-200">
            Checkpoint: {checkpointName}
          </span>
        </div>
        <p className="text-sm text-warning-600 dark:text-warning-400">{message}</p>
      </div>
      <Button
        variant="primary"
        size="sm"
        onClick={onOpen}
      >
        Review Now
      </Button>
    </div>
  )
}

export { CheckpointIndicator, CheckpointBanner, CheckpointInline }
export type { CheckpointIndicatorProps, CheckpointBannerProps, CheckpointInlineProps }