import React from 'react'
import { cn } from '../../lib/utils'
import { Shot } from './types'
import { Card } from '../ui/Card'
import { ProgressBar } from '../ui/ProgressBar'
import { Badge } from '../ui/Badge'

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
          <div className="w-full h-full flex items-center justify-center">
            <div className="text-center">
              <div className="w-12 h-12 mx-auto mb-2 rounded-full bg-primary-100 flex items-center justify-center">
                <svg className="w-6 h-6 text-primary-500 animate-spin" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
                </svg>
              </div>
              <span className="text-sm text-surface-500 dark:text-surface-400">Generating...</span>
            </div>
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
    </Card>
  )
}

export { CurrentlyGenerating }
