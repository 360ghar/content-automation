import { useState } from 'react'
import { Badge } from '../ui/Badge'
import { Button } from '../ui/Button'
import { useContinueStage, useExtendScope } from '@/hooks/usePipeline'
import { cn } from '@/lib/utils'

const STAGE_LABELS: Record<string, string> = {
  scripts: 'Scripts',
  prompts: 'Prompts',
  images: 'Images',
  videos: 'Videos',
  audio: 'Audio',
  assembly: 'Assembly',
}

interface StageCompleteCardProps {
  projectId: string
  completed: string
  next: string | null
  canContinue: boolean
  className?: string
}

export function StageCompleteCard({
  projectId,
  completed,
  next,
  canContinue,
  className,
}: StageCompleteCardProps) {
  const continueStage = useContinueStage()
  const extendScope = useExtendScope()
  const [loading, setLoading] = useState(false)

  const completedLabel = STAGE_LABELS[completed] || completed
  const nextLabel = next ? STAGE_LABELS[next] || next : null

  const handleContinue = async () => {
    setLoading(true)
    try {
      await continueStage.mutateAsync(projectId)
    } catch {
      // error is handled by the caller path
    } finally {
      setLoading(false)
    }
  }

  const handleExtend = async () => {
    if (!next) return
    setLoading(true)
    try {
      await extendScope.mutateAsync({ projectId, targetStage: next })
    } catch {
      // error is handled by the caller path
    } finally {
      setLoading(false)
    }
  }

  return (
    <div
      className={cn(
        'rounded-2xl border border-success-200 dark:border-success-800/50 bg-success-50/50 dark:bg-success-900/10 p-4',
        'shadow-soft transition-all duration-200',
        className
      )}
    >
      <div className="flex items-center gap-3 mb-2">
        <div className="flex items-center justify-center w-8 h-8 rounded-full bg-success-100 dark:bg-success-900/30">
          <svg className="w-4 h-4 text-success-600 dark:text-success-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
          </svg>
        </div>
        <Badge variant="success" size="md">
          {completedLabel} Complete
        </Badge>
      </div>

      <p className="text-sm text-surface-600 dark:text-surface-400 mb-3 ml-11">
        The <span className="font-medium text-surface-700 dark:text-surface-300">{completedLabel.toLowerCase()}</span> stage
        has finished successfully.
        {nextLabel && (
          <> Next up: <span className="font-medium text-surface-700 dark:text-surface-300">{nextLabel}</span>.</>
        )}
      </p>

      {nextLabel && (
        <div className="ml-11">
          {canContinue ? (
            <Button
              size="sm"
              variant="primary"
              loading={loading}
              onClick={handleContinue}
              rightIcon={
                <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 7l5 5m0 0l-5 5m5-5H6" />
                </svg>
              }
            >
              Continue to {nextLabel}
            </Button>
          ) : (
            <Button
              size="sm"
              variant="outline"
              loading={loading}
              onClick={handleExtend}
              rightIcon={
                <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 7l5 5m0 0l-5 5m5-5H6" />
                </svg>
              }
            >
              Generate {nextLabel}
            </Button>
          )}
        </div>
      )}
    </div>
  )
}
