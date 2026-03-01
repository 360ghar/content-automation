import React from 'react'
import { cn } from '../../lib/utils'
import { Badge } from '../ui/Badge'
import { CheckCircle, XCircle, AlertTriangle } from 'lucide-react'

interface QCResultBadgeProps {
  score: number
  passed: boolean
  issues?: string[]
  className?: string
}

export const QCResultBadge: React.FC<QCResultBadgeProps> = ({
  score,
  passed,
  issues = [],
  className,
}) => {
  const getScoreColor = () => {
    if (score >= 80) return 'text-green-600 dark:text-green-400'
    if (score >= 60) return 'text-yellow-600 dark:text-yellow-400'
    return 'text-red-600 dark:text-red-400'
  }

  const getScoreBg = () => {
    if (score >= 80) return 'bg-green-100 dark:bg-green-900/30'
    if (score >= 60) return 'bg-yellow-100 dark:bg-yellow-900/30'
    return 'bg-red-100 dark:bg-red-900/30'
  }

  return (
    <div className={cn('flex items-center gap-2', className)}>
      {/* Score */}
      <div
        className={cn(
          'flex items-center gap-1 px-2 py-0.5 rounded-full text-sm font-medium',
          getScoreBg(),
          getScoreColor()
        )}
      >
        {passed ? (
          <CheckCircle className="h-3.5 w-3.5" />
        ) : (
          <AlertTriangle className="h-3.5 w-3.5" />
        )}
        <span>QC: {score}%</span>
      </div>

      {/* Status indicator */}
      {passed ? (
        <Badge variant="success" size="sm">
          Passed
        </Badge>
      ) : (
        <Badge variant="error" size="sm">
          {issues.length > 0 ? `${issues.length} issues` : 'Failed'}
        </Badge>
      )}
    </div>
  )
}
