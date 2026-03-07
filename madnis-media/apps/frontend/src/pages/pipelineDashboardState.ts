import { PipelineStatus } from '@madnis-media/shared'

export interface PipelinePrimaryActionState {
  disabled: boolean
  label: string
}

export function isBoundaryPipelineStatus(status: PipelineStatus | null | undefined): boolean {
  return (
    status === PipelineStatus.STAGE_COMPLETE ||
    status === PipelineStatus.SCOPE_REACHED
  )
}

export function isPausedLikePipelineStatus(status: PipelineStatus | null | undefined): boolean {
  return status === PipelineStatus.PAUSED || isBoundaryPipelineStatus(status)
}

export function getCurrentPhaseDisplayStatus(
  status: PipelineStatus | null | undefined
): 'completed' | 'failed' | 'in_progress' {
  if (
    status === PipelineStatus.COMPLETED ||
    status === PipelineStatus.STAGE_COMPLETE ||
    status === PipelineStatus.SCOPE_REACHED
  ) {
    return 'completed'
  }

  if (status === PipelineStatus.FAILED) {
    return 'failed'
  }

  return 'in_progress'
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

  if (status === PipelineStatus.STAGE_COMPLETE) {
    return { disabled: true, label: 'Awaiting Stage Review' }
  }

  if (status === PipelineStatus.SCOPE_REACHED) {
    return { disabled: true, label: 'Scope Reached' }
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
  if (status === PipelineStatus.STAGE_COMPLETE) {
    return currentPhaseLabel ? `${currentPhaseLabel} (Stage complete)` : 'Stage Complete'
  }
  if (status === PipelineStatus.SCOPE_REACHED) {
    return currentPhaseLabel ? `${currentPhaseLabel} (Scope reached)` : 'Scope Reached'
  }
  if (status === PipelineStatus.PAUSED) {
    return currentPhaseLabel ? `${currentPhaseLabel} (Paused)` : 'Paused'
  }
  if (status === PipelineStatus.RUNNING) {
    return currentPhaseLabel || 'In Progress'
  }
  return currentPhaseLabel || 'Not Started'
}