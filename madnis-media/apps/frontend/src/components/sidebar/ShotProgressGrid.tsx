import React from 'react'
import { cn } from '../../lib/utils'
import {
  CheckCircle,
  Loader2,
  Clock,
  XCircle,
  Eye,
} from 'lucide-react'
import type { ShotProgress } from '../../types'

interface ShotProgressGridProps {
  shots: Record<string, ShotProgress>
  totalShots?: number
  onShotClick?: (shotId: string) => void
  className?: string
}

const statusConfig = {
  pending: {
    icon: <Clock className="h-3 w-3" />,
    bgColor: 'bg-surface-200 dark:bg-surface-700',
    textColor: 'text-surface-500 dark:text-surface-400',
  },
  generating: {
    icon: <Loader2 className="h-3 w-3 animate-spin" />,
    bgColor: 'bg-blue-100 dark:bg-blue-900/30',
    textColor: 'text-blue-600 dark:text-blue-400',
  },
  qc: {
    icon: <Eye className="h-3 w-3" />,
    bgColor: 'bg-yellow-100 dark:bg-yellow-900/30',
    textColor: 'text-yellow-600 dark:text-yellow-400',
  },
  complete: {
    icon: <CheckCircle className="h-3 w-3" />,
    bgColor: 'bg-green-100 dark:bg-green-900/30',
    textColor: 'text-green-600 dark:text-green-400',
  },
  failed: {
    icon: <XCircle className="h-3 w-3" />,
    bgColor: 'bg-red-100 dark:bg-red-900/30',
    textColor: 'text-red-600 dark:text-red-400',
  },
}

type DisplayShotStatus = keyof typeof statusConfig

function toDisplayShotStatus(status: ShotProgress['status']): DisplayShotStatus {
  switch (status) {
    case 'running':
    case 'paused':
    case 'generating':
    case 'processing':
    case 'regenerating':
      return 'generating'
    case 'complete':
    case 'completed':
    case 'approved':
      return 'complete'
    case 'rejected':
    case 'cancelled':
    case 'failed':
      return 'failed'
    case 'qc':
      return 'qc'
    case 'pending':
    case 'pending_approval':
    default:
      return 'pending'
  }
}

export const ShotProgressGrid: React.FC<ShotProgressGridProps> = ({
  shots,
  totalShots = 8,
  onShotClick,
  className,
}) => {
  const shotIds = Object.keys(shots)
  const displayCount = Math.max(shotIds.length, totalShots)

  // Create array of shot numbers
  const shotNumbers = Array.from({ length: displayCount }, (_, i) => i + 1)

  // Get status for a shot by index
  const getShotStatus = (index: number): ShotProgress['status'] => {
    const shotId = shotIds[index]
    return shotId ? shots[shotId]?.status : 'pending'
  }

  // Count by status
  const statusCounts = {
    complete: 0,
    generating: 0,
    pending: 0,
    failed: 0,
    qc: 0,
  }
  Object.values(shots).forEach((shot) => {
    const displayStatus = toDisplayShotStatus(shot.status)
    statusCounts[displayStatus]++
  })

  return (
    <div className={cn('space-y-2', className)}>
      {/* Status summary */}
      <div className="flex items-center gap-3 text-xs text-surface-500 dark:text-surface-400">
        <span className="flex items-center gap-1">
          <CheckCircle className="h-3 w-3 text-green-500" />
          {statusCounts.complete}
        </span>
        <span className="flex items-center gap-1">
          <Loader2 className="h-3 w-3 text-blue-500" />
          {statusCounts.generating}
        </span>
        <span className="flex items-center gap-1">
          <Clock className="h-3 w-3 text-surface-400" />
          {statusCounts.pending}
        </span>
        {statusCounts.failed > 0 && (
          <span className="flex items-center gap-1">
            <XCircle className="h-3 w-3 text-red-500" />
            {statusCounts.failed}
          </span>
        )}
      </div>

      {/* Shot grid */}
      <div className="grid grid-cols-8 gap-1">
        {shotNumbers.map((num, index) => {
          const status = getShotStatus(index)
          const config = statusConfig[toDisplayShotStatus(status)]
          const shotId = shotIds[index]
          const isClickable = onShotClick && shotId

          return (
            <button
              key={index}
              onClick={() => isClickable && onShotClick(shotId)}
              disabled={!isClickable}
              className={cn(
                'aspect-square rounded-md flex items-center justify-center text-xs font-medium transition-all',
                config.bgColor,
                config.textColor,
                isClickable && 'cursor-pointer hover:opacity-80',
                !isClickable && 'cursor-default'
              )}
              title={`Shot ${num}: ${status}`}
            >
              {config.icon}
            </button>
          )
        })}
      </div>

      {/* Legend */}
      <div className="flex flex-wrap gap-2 text-xs text-surface-500 dark:text-surface-400">
        <span>C = Complete</span>
        <span>G = Generating</span>
        <span>P = Pending</span>
      </div>
    </div>
  )
}
