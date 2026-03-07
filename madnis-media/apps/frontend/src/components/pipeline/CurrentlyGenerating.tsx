import React from 'react'
import { cn } from '../../lib/utils'
import { Shot } from './types'
import { Card } from '../ui/Card'
import { ProgressBar } from '../ui/ProgressBar'
import { Badge } from '../ui/Badge'
import { Skeleton } from '../ui/Skeleton'

interface CurrentlyGeneratingProps {
  shot: Shot
  progress: number
  estimatedTimeRemaining?: number
  className?: string
}

const CurrentlyGenerating: React.FC<CurrentlyGeneratingProps> = ({
  shot,
  progress,
  estimatedTimeRemaining,
  className,
}) => {
  const formatTime = (seconds: number): string => {
    if (seconds < 60) return `${Math.round(seconds)}s`
    const minutes = Math.floor(seconds / 60)
    const secs = Math.round(seconds % 60)
    return `${minutes}m ${secs}s`
  }

  return (
    <Card className={cn('p-4', className)}>
      <div className="flex items-center gap-2 mb-3">
        <div className="w-2 h-2 rounded-full bg-primary-500 animate-pulse" />
        <span className="text-sm font-medium text-primary-600">Generating Shot #{shot.number}</span>
      </div>

      <div className="relative aspect-video rounded-lg overflow-hidden bg-surface-100 dark:bg-surface-800 mb-3">
        {shot.thumbnail ? (
          <img
            src={shot.thumbnail}
            alt={`Shot ${shot.number}`}
            className="w-full h-full object-cover"
          />
        ) : (
          <div className="flex h-full flex-col justify-end gap-3 p-4">
            <Skeleton variant="rectangular" height={120} className="w-full" />
            <Skeleton variant="text" width="72%" />
            <Skeleton variant="text" width="54%" />
          </div>
        )}

        <div className="absolute inset-0 bg-gradient-to-t from-black/30 to-transparent" />

        <div className="absolute top-2 right-2">
          <Badge variant="info" size="sm" dot>
            Live
          </Badge>
        </div>
      </div>

      <ProgressBar
        value={progress}
        showValue
        variant="primary"
        size="md"
        className="mb-3"
      />

      <div className="flex items-center justify-between text-sm">
        <div>
          <span className="text-surface-500 dark:text-surface-400">Estimated time: </span>
          <span className="font-medium text-surface-700 dark:text-surface-300">
            {estimatedTimeRemaining ? formatTime(estimatedTimeRemaining) : 'Calculating...'}
          </span>
        </div>
      </div>

      {shot.motionDescription && (
        <div className="mt-3 pt-3 border-t border-surface-200 dark:border-surface-700">
          <p className="text-xs text-surface-500 dark:text-surface-400 mb-1">Motion</p>
          <p className="text-sm text-surface-700 dark:text-surface-300">{shot.motionDescription}</p>
        </div>
      )}

      {(shot.streamText || shot.prompt) && (
        <div className="mt-3 border-t border-surface-200 pt-3 dark:border-surface-700">
          <p className="mb-1 text-xs text-surface-500 dark:text-surface-400">Prompt Stream</p>
          <p className="text-sm text-surface-700 dark:text-surface-300">
            {shot.streamText || shot.prompt}
          </p>
        </div>
      )}
    </Card>
  )
}

export { CurrentlyGenerating }
