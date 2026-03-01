import React, { useState } from 'react'
import { cn } from '../../lib/utils'
import { ActivityEvent } from './types'
import { Card } from '../ui/Card'

interface ActivityLogTabProps {
  activities: ActivityEvent[]
  onViewItem?: (event: ActivityEvent) => void
  className?: string
}

const ActivityLogTab: React.FC<ActivityLogTabProps> = ({
  activities,
  onViewItem,
  className,
}) => {
  const [filter, setFilter] = useState<'all' | 'generation' | 'qc' | 'system' | 'error'>('all')
  const [expandedId, setExpandedId] = useState<string | null>(null)

  const filteredActivities = activities.filter(
    (a) => filter === 'all' || a.category === filter
  )

  const statusIcons: Record<string, React.ReactNode> = {
    success: (
      <svg className="w-4 h-4 text-success-500" fill="currentColor" viewBox="0 0 20 20">
        <path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zm3.707-9.293a1 1 0 00-1.414-1.414L9 10.586 7.707 9.293a1 1 0 00-1.414 1.414l2 2a1 1 0 001.414 0l4-4z" clipRule="evenodd" />
      </svg>
    ),
    error: (
      <svg className="w-4 h-4 text-error-500" fill="currentColor" viewBox="0 0 20 20">
        <path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zM8.707 7.293a1 1 0 00-1.414 1.414L8.586 10l-1.293 1.293a1 1 0 101.414 1.414L10 11.414l1.293 1.293a1 1 0 001.414-1.414L11.414 10l1.293-1.293a1 1 0 00-1.414-1.414L10 8.586 8.707 7.293z" clipRule="evenodd" />
      </svg>
    ),
    pending: (
      <svg className="w-4 h-4 text-surface-400" fill="currentColor" viewBox="0 0 20 20">
        <path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zm1-12a1 1 0 10-2 0v4a1 1 0 00.293.707l2.828 2.829a1 1 0 101.415-1.415L11 9.586V6z" clipRule="evenodd" />
      </svg>
    ),
    running: (
      <svg className="w-4 h-4 text-primary-500 animate-spin" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
      </svg>
    ),
  }

  const categoryColors: Record<string, string> = {
    generation: 'bg-primary-100 dark:bg-primary-900/30 text-primary-700 dark:text-primary-400',
    qc: 'bg-success-100 dark:bg-success-900/30 text-success-700 dark:text-success-400',
    system: 'bg-surface-100 dark:bg-surface-800 text-surface-700 dark:text-surface-300',
    error: 'bg-error-100 dark:bg-error-900/30 text-error-700 dark:text-error-400',
  }

  const formatTime = (date: Date): string => {
    return date.toLocaleTimeString('en-US', {
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
    })
  }

  return (
    <div className={cn('space-y-4', className)}>
      <div className="flex items-center gap-2">
        {(['all', 'generation', 'qc', 'system', 'error'] as const).map((cat) => (
          <button
            key={cat}
            onClick={() => setFilter(cat)}
            className={cn(
              'px-3 py-1.5 text-sm font-medium rounded-lg transition-colors capitalize',
              filter === cat
                ? 'bg-primary-100 dark:bg-primary-900/30 text-primary-700 dark:text-primary-400'
                : 'text-surface-500 dark:text-surface-400 hover:text-surface-700 dark:hover:text-surface-200 hover:bg-surface-100 dark:hover:bg-surface-800'
            )}
          >
            {cat}
          </button>
        ))}
      </div>

      <div className="space-y-2">
        {filteredActivities.map((event) => (
          <Card
            key={event.id}
            className={cn(
              'p-3 transition-all',
              expandedId === event.id && 'ring-2 ring-primary-300 dark:ring-primary-700'
            )}
          >
            <div className="flex items-start gap-3">
              <div className="mt-0.5">{statusIcons[event.status]}</div>
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-2 mb-1">
                  <span className={cn('text-xs px-2 py-0.5 rounded-full capitalize', categoryColors[event.category])}>
                    {event.category}
                  </span>
                  <span className="text-xs text-surface-400 dark:text-surface-500">{formatTime(event.timestamp)}</span>
                </div>
                <p className="text-sm text-surface-700 dark:text-surface-300">{event.message}</p>
                
                {event.details && expandedId === event.id && (
                  <div className="mt-2 p-2 bg-surface-50 dark:bg-surface-800 rounded text-xs font-mono text-surface-600 dark:text-surface-400 overflow-x-auto">
                    {event.details}
                  </div>
                )}
              </div>
              <div className="flex items-center gap-2">
                {event.details && (
                  <button
                    onClick={() => setExpandedId(expandedId === event.id ? null : event.id)}
                    className="text-xs text-primary-600 dark:text-primary-400 hover:text-primary-700 dark:hover:text-primary-300"
                  >
                    {expandedId === event.id ? 'Hide' : 'Details'}
                  </button>
                )}
                {event.relatedItemId && (
                  <button
                    onClick={() => onViewItem?.(event)}
                    className="text-xs text-primary-600 dark:text-primary-400 hover:text-primary-700 dark:hover:text-primary-300"
                  >
                    View
                  </button>
                )}
              </div>
            </div>
          </Card>
        ))}
      </div>

      {filteredActivities.length === 0 && (
        <div className="text-center py-8">
          <p className="text-surface-500 dark:text-surface-400">No activity yet</p>
        </div>
      )}
    </div>
  )
}

export { ActivityLogTab }
