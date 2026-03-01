import React from 'react'
import { cn } from '../../lib/utils'
import {
  CheckCircle,
  AlertCircle,
  Info,
  AlertTriangle,
  Loader2,
} from 'lucide-react'
import type { ActivityEntry } from '../../types'

interface LiveActivityFeedProps {
  activities: ActivityEntry[]
  maxItems?: number
  showLoadMore?: boolean
  onLoadMore?: () => void
  className?: string
}

const iconMap = {
  success: <CheckCircle className="h-4 w-4 text-green-500" />,
  error: <AlertCircle className="h-4 w-4 text-red-500" />,
  warning: <AlertTriangle className="h-4 w-4 text-yellow-500" />,
  info: <Info className="h-4 w-4 text-blue-500" />,
}

function formatTimestamp(timestamp: string): string {
  const date = new Date(timestamp)
  const now = new Date()
  const diffMs = now.getTime() - date.getTime()
  const diffSec = Math.floor(diffMs / 1000)

  if (diffSec < 60) return 'Just now'
  if (diffSec < 3600) return `${Math.floor(diffSec / 60)}m ago`
  if (diffSec < 86400) return `${Math.floor(diffSec / 3600)}h ago`
  return date.toLocaleTimeString()
}

export const LiveActivityFeed: React.FC<LiveActivityFeedProps> = ({
  activities,
  maxItems = 10,
  showLoadMore = false,
  onLoadMore,
  className,
}) => {
  const displayedActivities = activities.slice(0, maxItems)

  if (activities.length === 0) {
    return (
      <div className={cn('text-center py-4', className)}>
        <p className="text-sm text-surface-500 dark:text-surface-400">
          No activity yet
        </p>
      </div>
    )
  }

  return (
    <div className={cn('space-y-2', className)}>
      <div className="space-y-1.5 max-h-64 overflow-y-auto">
        {displayedActivities.map((activity) => (
          <div
            key={activity.id}
            className="flex items-start gap-2 py-1.5 px-2 rounded-md hover:bg-surface-100 dark:hover:bg-surface-800 transition-colors"
          >
            <div className="flex-shrink-0 mt-0.5">
              {iconMap[activity.type]}
            </div>
            <div className="flex-1 min-w-0">
              <p className="text-sm text-surface-700 dark:text-surface-300 truncate">
                {activity.message}
              </p>
              <p className="text-xs text-surface-400 dark:text-surface-500">
                {formatTimestamp(activity.timestamp)}
              </p>
            </div>
          </div>
        ))}
      </div>

      {showLoadMore && activities.length > maxItems && onLoadMore && (
        <button
          onClick={onLoadMore}
          className="w-full text-sm text-primary-600 dark:text-primary-400 hover:text-primary-700 dark:hover:text-primary-300 py-1"
        >
          Show {activities.length - maxItems} more activities
        </button>
      )}
    </div>
  )
}
