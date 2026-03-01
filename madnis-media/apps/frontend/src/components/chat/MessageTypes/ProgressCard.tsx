import React from 'react'
import { cn } from '../../../lib/utils'
import { Card, CardBody } from '../../ui/Card'
import { ProgressBar } from '../../ui/ProgressBar'
import { Badge } from '../../ui/Badge'
import { Clock } from 'lucide-react'
import type { PipelinePhase } from '../../../types'
import { PipelinePhase as PP } from '@madnis-media/shared'

interface ProgressCardProps {
  phase: PipelinePhase
  progress: number
  estimatedTime?: number
  message?: string
  className?: string
}

const PHASE_LABELS: Record<PipelinePhase, string> = {
  [PP.IDEATION]: 'Ideation',
  [PP.SCRIPT_GENERATION]: 'Script Writing',
  [PP.ASSET_GENERATION]: 'Asset Generation',
  [PP.SHOT_PROMPT_BUILDING]: 'Shot Prompts',
  [PP.FRAME_GENERATION]: 'Frame Generation',
  [PP.VIDEO_GENERATION]: 'Video Generation',
  [PP.AUDIO_PRODUCTION]: 'Audio Production',
  [PP.ASSEMBLY_EXPORT]: 'Export',
}

const PHASE_ICONS: Record<PipelinePhase, string> = {
  [PP.IDEATION]: '💭',
  [PP.SCRIPT_GENERATION]: '📝',
  [PP.ASSET_GENERATION]: '🎨',
  [PP.SHOT_PROMPT_BUILDING]: '🧭',
  [PP.FRAME_GENERATION]: '🖼️',
  [PP.VIDEO_GENERATION]: '🎬',
  [PP.AUDIO_PRODUCTION]: '🎵',
  [PP.ASSEMBLY_EXPORT]: '📤',
}

const ProgressCard: React.FC<ProgressCardProps> = ({
  phase,
  progress,
  estimatedTime,
  message,
  className,
}) => {
  const phaseLabel = PHASE_LABELS[phase] || phase
  const phaseIcon = PHASE_ICONS[phase] || '⚙️'

  const formatTime = (seconds: number): string => {
    if (seconds < 60) return `${seconds}s`
    if (seconds < 3600) {
      const mins = Math.floor(seconds / 60)
      const secs = seconds % 60
      return secs > 0 ? `${mins}m ${secs}s` : `${mins}m`
    }
    const hours = Math.floor(seconds / 3600)
    const mins = Math.floor((seconds % 3600) / 60)
    return mins > 0 ? `${hours}h ${mins}m` : `${hours}h`
  }

  return (
    <Card className={cn('max-w-sm', className)}>
      <CardBody>
        <div className="flex items-center gap-3 mb-4">
          <div className="w-10 h-10 rounded-full bg-primary-100 dark:bg-primary-900/30 flex items-center justify-center text-lg">
            {phaseIcon}
          </div>
          <div className="flex-1">
            <div className="flex items-center gap-2">
              <h4 className="text-sm font-medium text-surface-900 dark:text-surface-100">
                {phaseLabel}
              </h4>
              <Badge variant="info" size="sm" dot>
                In Progress
              </Badge>
            </div>
            {message && (
              <p className="text-xs text-surface-500 dark:text-surface-400 mt-0.5">
                {message}
              </p>
            )}
          </div>
        </div>

        <ProgressBar
          value={progress}
          showValue
          size="md"
          variant="primary"
          className="mb-3"
        />

        <div className="flex items-center justify-between text-xs text-surface-500 dark:text-surface-400">
          <span>{Math.round(progress)}% complete</span>
          {estimatedTime && estimatedTime > 0 && (
            <div className="flex items-center gap-1">
              <Clock className="h-3 w-3" />
              <span>~{formatTime(estimatedTime)} remaining</span>
            </div>
          )}
        </div>
      </CardBody>
    </Card>
  )
}

export { ProgressCard }
export type { ProgressCardProps }