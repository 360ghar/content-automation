import { PipelineStatus } from '@madnis-media/shared'

export interface PipelinePrimaryActionState {
  disabled: boolean
  label: string
}

export function getPipelinePrimaryActionState(
  status: PipelineStatus | null | undefined
): PipelinePrimaryActionState {
  if (status === PipelineStatus.RUNNING) {
    return { disabled: false, label: 'Pause Pipeline' }
  }

  if (status === PipelineStatus.PAUSED) {
    return { disabled: false, label: 'Resume Pipeline' }
  }

  if (status === PipelineStatus.CHECKPOINT) {
    return { disabled: true, label: 'Awaiting Review' }
  }

  if (status === PipelineStatus.COMPLETED) {
    return { disabled: true, label: 'Pipeline Complete' }
  }

  if (status === PipelineStatus.FAILED) {
    return { disabled: true, label: 'Pause Unavailable' }
  }

  if (status === PipelineStatus.CANCELLED) {
    return { disabled: true, label: 'Pipeline Cancelled' }
  }

  return { disabled: true, label: 'Pipeline Not Started' }
}

export function getPipelinePhaseBadgeLabel(
  status: PipelineStatus | null | undefined,
  currentPhaseLabel: string | null
): string {
  if (status === PipelineStatus.COMPLETED) return 'Complete'
  if (status === PipelineStatus.FAILED) return 'Failed'
  if (status === PipelineStatus.CANCELLED) return 'Cancelled'
  if (status === PipelineStatus.CHECKPOINT) {
    return currentPhaseLabel ? `${currentPhaseLabel} (Awaiting review)` : 'Awaiting Review'
  }
  if (status === PipelineStatus.PAUSED) {
    return currentPhaseLabel ? `${currentPhaseLabel} (Paused)` : 'Paused'
  }
  if (status === PipelineStatus.RUNNING) {
    return currentPhaseLabel || 'In Progress'
  }
  return currentPhaseLabel || 'Not Started'
}