import React from 'react'
import type { PipelineStatus } from '@madnis-media/shared'

import { Share2 } from 'lucide-react'

import { Badge } from '../ui/Badge'
import { Button } from '../ui/Button'
import { Card } from '../ui/Card'
import { ProgressBar } from '../ui/ProgressBar'
import type {
  GenerationWorkspaceModel,
  WorkspaceConnectionStatus,
} from '@/features/workspace/model/types'

function connectionVariant(status: WorkspaceConnectionStatus) {
  if (status === 'connected') return 'success'
  if (status === 'error') return 'error'
  if (status === 'connecting') return 'info'
  return 'default'
}

export interface GenerationStageHeaderProps {
  projectName: string
  connectionStatus: WorkspaceConnectionStatus
  generation: GenerationWorkspaceModel
  pipelineStatus: PipelineStatus | null
  checkpointPhase: string | null
  pipelineProgress: number
  isPaused: boolean
  isUpdatingPipelineState: boolean
  isExporting: boolean
  showTrace: boolean
  onToggleTrace: () => void
  onOpenChat: () => void
  onShare?: () => void
  onPauseResume?: () => void
  onExport?: () => void
}

export const GenerationStageHeader: React.FC<GenerationStageHeaderProps> = ({
  projectName,
  connectionStatus,
  generation,
  pipelineStatus,
  checkpointPhase,
  pipelineProgress,
  isPaused,
  isUpdatingPipelineState,
  isExporting,
  showTrace,
  onToggleTrace,
  onOpenChat,
  onShare,
  onPauseResume,
  onExport,
}) => {
  return (
    <div className="border-b border-surface-200/80 bg-white/85 px-4 py-4 backdrop-blur dark:border-surface-800 dark:bg-surface-950/80">
      <div className="flex flex-col gap-4 xl:flex-row xl:items-end xl:justify-between">
        <div>
          <div className="text-xs uppercase tracking-[0.24em] text-surface-500 dark:text-surface-400">
            Unified Workspace
          </div>
          <div className="mt-2 text-2xl font-semibold text-surface-900 dark:text-surface-100">
            {projectName}
          </div>
          <div className="mt-2 flex flex-wrap items-center gap-2">
            <Badge variant={connectionVariant(connectionStatus)}>{connectionStatus}</Badge>
            {generation.currentStage && (
              <Badge variant="info">{generation.currentStage}</Badge>
            )}
            {pipelineStatus && <Badge variant="default">{pipelineStatus}</Badge>}
            {checkpointPhase && <Badge variant="warning">checkpoint</Badge>}
          </div>
        </div>

        <div className="grid gap-3 sm:grid-cols-2 xl:min-w-[32rem] xl:grid-cols-[minmax(0,1fr)_auto] xl:items-end">
          <Card className="border-surface-200/80 bg-surface-50/80 p-4 dark:border-surface-800 dark:bg-surface-900/60">
            <div className="text-xs uppercase tracking-[0.2em] text-surface-500 dark:text-surface-400">
              Overall Progress
            </div>
            <div className="mt-2">
              <ProgressBar value={pipelineProgress} showValue />
            </div>
          </Card>

          <div className="flex flex-wrap items-center gap-2 xl:justify-end">
            <Button
              variant={showTrace ? 'primary' : 'ghost'}
              size="sm"
              onClick={onToggleTrace}
            >
              {showTrace ? 'Hide Trace' : 'Show Trace'}
            </Button>
            <Button variant="ghost" size="sm" onClick={onOpenChat}>
              Chat
            </Button>
            <Button variant="ghost" size="sm" onClick={onShare}>
              <Share2 className="mr-2 h-4 w-4" />
              Share
            </Button>
            <Button
              variant="secondary"
              size="sm"
              onClick={onPauseResume}
              disabled={isUpdatingPipelineState || !pipelineStatus}
            >
              {isPaused ? 'Resume' : 'Pause'}
            </Button>
            <Button variant="primary" size="sm" onClick={onExport} disabled={isExporting}>
              Export
            </Button>
          </div>
        </div>
      </div>
    </div>
  )
}

export default GenerationStageHeader
