import React, { useState } from 'react'
import { cn } from '../../lib/utils'
import { Shot } from './types'
import { Card } from '../ui/Card'
import { Button } from '../ui/Button'
import { Skeleton } from '../ui/Skeleton'
import { ShotGrid } from './ShotGrid'
import { CurrentlyGenerating } from './CurrentlyGenerating'

interface ShotsTabProps {
  shots: Shot[]
  loading?: boolean
  currentlyGenerating?: Shot | Shot[] | null
  generatingProgress?: number
  estimatedTimeRemaining?: number
  onShotClick?: (shot: Shot) => void
  onBatchRegenerate?: (shots: Shot[]) => void
  className?: string
}

const ShotsTab: React.FC<ShotsTabProps> = ({
  shots,
  loading = false,
  currentlyGenerating,
  generatingProgress = 0,
  estimatedTimeRemaining,
  onShotClick,
  onBatchRegenerate,
  className,
}) => {
  const [selectedShots, setSelectedShots] = useState<Set<string>>(new Set())
  const generatingShots = Array.isArray(currentlyGenerating)
    ? currentlyGenerating
    : currentlyGenerating
      ? [currentlyGenerating]
      : []

  const failedShots = shots.filter((s) => s.status === 'failed')
  const completeCount = shots.filter((s) => s.status === 'complete').length
  const totalCount = shots.length

  const selectAllFailed = () => {
    setSelectedShots(new Set(failedShots.map((s) => s.id)))
  }

  if (loading && shots.length === 0) {
    return (
      <div className={cn('space-y-4', className)}>
        <div className="flex items-center gap-4">
          <Skeleton className="h-5 w-40" />
        </div>
        <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 gap-3">
          {Array.from({ length: 8 }, (_, i) => (
            <Card key={i} className="p-2">
              <Skeleton className="aspect-video w-full rounded-lg mb-2" />
              <Skeleton className="h-4 w-1/2 mb-1" />
              <Skeleton className="h-3 w-1/3" />
            </Card>
          ))}
        </div>
      </div>
    )
  }

  return (
    <div className={cn('space-y-4', className)}>
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-4">
          <span className="text-sm text-surface-600 dark:text-surface-400">
            {completeCount}/{totalCount} shots complete
          </span>
          {failedShots.length > 0 && (
            <span className="text-sm text-error-600 dark:text-error-400">
              {failedShots.length} failed
            </span>
          )}
        </div>
        {failedShots.length > 0 && onBatchRegenerate && (
          <div className="flex items-center gap-2">
            <Button variant="ghost" size="sm" onClick={selectAllFailed}>
              Select Failed
            </Button>
            <Button
              variant="outline"
              size="sm"
              onClick={() => onBatchRegenerate?.(failedShots)}
              disabled={failedShots.length === 0}
            >
              Regenerate Failed ({failedShots.length})
            </Button>
          </div>
        )}
      </div>

      {generatingShots.length > 0 && (
        <div className="grid gap-3 lg:grid-cols-2">
          {generatingShots.map((shot) => (
            <CurrentlyGenerating
              key={shot.id}
              shot={shot}
              progress={generatingProgress}
              estimatedTimeRemaining={estimatedTimeRemaining}
            />
          ))}
        </div>
      )}

      <Card className="p-4">
        <ShotGrid shots={shots} onShotClick={onShotClick} />
      </Card>

      {selectedShots.size > 0 && onBatchRegenerate && (
        <div className="fixed bottom-4 left-1/2 -translate-x-1/2 bg-surface-800 text-white px-4 py-3 rounded-lg shadow-lg flex items-center gap-4">
          <span className="text-sm">{selectedShots.size} shots selected</span>
          <Button
            variant="primary"
            size="sm"
            onClick={() => {
              const selected = shots.filter((s) => selectedShots.has(s.id))
              onBatchRegenerate?.(selected)
              setSelectedShots(new Set())
            }}
          >
            Regenerate Selected
          </Button>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => setSelectedShots(new Set())}
            className="text-white hover:bg-surface-700"
          >
            Cancel
          </Button>
        </div>
      )}
    </div>
  )
}

export { ShotsTab }
