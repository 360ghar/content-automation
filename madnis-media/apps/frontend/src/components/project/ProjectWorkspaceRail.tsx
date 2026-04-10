import React from 'react'

import { Badge } from '../ui/Badge'
import { Button } from '../ui/Button'
import { Card, CardBody, CardHeader } from '../ui/Card'
import { ProgressBar } from '../ui/ProgressBar'
import { ModeSwitcher } from './ModeSwitcher'
import type { ProjectMode } from './ModeSwitcher'
import type { PipelineResponse } from '../../services/pipelineService'
import type { WorkspaceConnectionStatus } from '@/features/workspace/model/types'

interface ProjectWorkspaceRailProps {
  mode: ProjectMode
  onModeChange: (mode: ProjectMode) => void
  connectionStatus: WorkspaceConnectionStatus
  pipeline: PipelineResponse | null
  onShare: () => void
  onExport: () => void
  onPauseResume?: () => void
  isUpdatingPipelineState?: boolean
  onOpenCheckpoint?: () => void
}

function connectionVariant(status: WorkspaceConnectionStatus) {
  if (status === 'connected') return 'success'
  if (status === 'error') return 'error'
  if (status === 'connecting') return 'info'
  return 'default'
}

export const ProjectWorkspaceRail: React.FC<ProjectWorkspaceRailProps> = ({
  mode,
  onModeChange,
  connectionStatus,
  pipeline,
  onShare,
  onExport,
  onPauseResume,
  isUpdatingPipelineState = false,
  onOpenCheckpoint,
}) => {
  return (
    <aside className="sticky top-0 flex h-full flex-col gap-4 overflow-auto p-4">
      <Card>
        <CardBody className="space-y-4">
          <ModeSwitcher value={mode} onChange={onModeChange} className="w-full justify-center" />
          <div className="flex items-center justify-between">
            <span className="text-sm text-surface-500 dark:text-surface-400">Connection</span>
            <Badge variant={connectionVariant(connectionStatus)}>{connectionStatus}</Badge>
          </div>
          <div className="space-y-2">
            <div className="flex items-center justify-between text-sm">
              <span className="text-surface-500 dark:text-surface-400">Phase</span>
              <span className="font-medium text-surface-800 dark:text-surface-100">
                {pipeline?.current_phase?.replace(/_/g, ' ') || 'idle'}
              </span>
            </div>
            <ProgressBar value={Number(pipeline?.progress || 0)} showValue />
          </div>
          <div className="flex flex-wrap gap-2">
            {pipeline?.current_stage && <Badge variant="info">{pipeline.current_stage}</Badge>}
            {pipeline?.status && <Badge variant="default">{pipeline.status}</Badge>}
            {pipeline?.checkpoint_required && (
              <Button variant="secondary" size="sm" onClick={onOpenCheckpoint}>
                Review Checkpoint
              </Button>
            )}
          </div>
        </CardBody>
      </Card>

      <Card>
        <CardHeader title="Actions" />
        <CardBody className="space-y-2">
          {pipeline?.status && (
            <Button
              variant="ghost"
              size="sm"
              className="w-full"
              onClick={onPauseResume}
              disabled={isUpdatingPipelineState}
            >
              {pipeline.status === 'paused' ? 'Resume Pipeline' : 'Pause Pipeline'}
            </Button>
          )}
          <Button variant="primary" size="sm" className="w-full" onClick={onShare}>
            Share
          </Button>
          <Button variant="secondary" size="sm" className="w-full" onClick={onExport}>
            Open Better View
          </Button>
        </CardBody>
      </Card>
    </aside>
  )
}
