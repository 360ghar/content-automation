import React from 'react'
import { cn } from '../../lib/utils'
import { Card } from '../ui/Card'

interface QuickStatsProps {
  duration: number
  shotsComplete: number
  shotsTotal: number
  cost: number
  eta: number
  className?: string
}

const QuickStats: React.FC<QuickStatsProps> = ({
  duration,
  shotsComplete,
  shotsTotal,
  cost,
  eta,
  className,
}) => {
  const formatDuration = (seconds: number): string => {
    if (seconds < 60) return `${seconds}s`
    if (seconds < 3600) {
      const minutes = Math.floor(seconds / 60)
      const secs = seconds % 60
      return `${minutes}m ${secs}s`
    }
    const hours = Math.floor(seconds / 3600)
    const minutes = Math.floor((seconds % 3600) / 60)
    return `${hours}h ${minutes}m`
  }

  const formatCost = (amount: number): string => {
    return `$${amount.toFixed(2)}`
  }

  const stats = [
    {
      label: 'Duration',
      value: formatDuration(duration),
      icon: (
        <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
        </svg>
      ),
    },
    {
      label: 'Shots',
      value: `${shotsComplete}/${shotsTotal}`,
      progress: shotsTotal > 0 ? (shotsComplete / shotsTotal) * 100 : 0,
      icon: (
        <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 16l4.586-4.586a2 2 0 012.828 0L16 16m-2-2l1.586-1.586a2 2 0 012.828 0L20 14m-6-6h.01M6 20h12a2 2 0 002-2V6a2 2 0 00-2-2H6a2 2 0 00-2 2v12a2 2 0 002 2z" />
        </svg>
      ),
    },
    {
      label: 'Cost',
      value: formatCost(cost),
      icon: (
        <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8c-1.657 0-3 .895-3 2s1.343 2 3 2 3 .895 3 2-1.343 2-3 2m0-8c1.11 0 2.08.402 2.599 1M12 8V7m0 1v8m0 0v1m0-1c-1.11 0-2.08-.402-2.599-1M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
        </svg>
      ),
    },
    {
      label: 'ETA',
      value: formatDuration(eta),
      icon: (
        <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 10V3L4 14h7v7l9-11h-7z" />
        </svg>
      ),
    },
  ]

  return (
    <div className={cn('grid grid-cols-2 gap-3', className)}>
      {stats.map((stat) => (
        <Card key={stat.label} className="p-3">
          <div className="flex items-center gap-2 mb-2">
            <div className="text-surface-400 dark:text-surface-500">{stat.icon}</div>
            <span className="text-xs text-surface-500 dark:text-surface-400">{stat.label}</span>
          </div>
          <div className="text-lg font-semibold text-surface-800 dark:text-surface-200">{stat.value}</div>
          {stat.progress !== undefined && (
            <div className="mt-2 w-full h-1 bg-surface-200 dark:bg-surface-700 rounded-full overflow-hidden">
              <div
                className="h-full bg-primary-500 rounded-full transition-all duration-300"
                style={{ width: `${stat.progress}%` }}
              />
            </div>
          )}
        </Card>
      ))}
    </div>
  )
}

export { QuickStats }
