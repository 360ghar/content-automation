import type { ProjectConfig } from '@madnis-media/shared'

export interface ProjectSetupDraft {
  aspectRatio: string
  resolution: string
  frameRate: string
  targetDuration: string
  targetStage: string
  skipAudio: boolean
  qcRequired: boolean
  requireApproval: boolean
}

export type ProjectSetupField = keyof ProjectSetupDraft

export function createProjectSetupDraft(config: ProjectConfig): ProjectSetupDraft {
  return {
    aspectRatio: config.aspect_ratio,
    resolution: config.target_resolution,
    frameRate: String(config.frame_rate),
    targetDuration: config.target_duration ? String(config.target_duration) : '',
    targetStage: config.target_stage,
    skipAudio: config.skip_audio,
    qcRequired: config.qc_required,
    requireApproval: config.require_approval,
  }
}

export function applyProjectSetupDefaults(
  current: ProjectSetupDraft,
  defaults: ProjectConfig,
  dirtyFields: ReadonlySet<ProjectSetupField>
): ProjectSetupDraft {
  const nextDefaults = createProjectSetupDraft(defaults)

  return {
    aspectRatio: dirtyFields.has('aspectRatio') ? current.aspectRatio : nextDefaults.aspectRatio,
    resolution: dirtyFields.has('resolution') ? current.resolution : nextDefaults.resolution,
    frameRate: dirtyFields.has('frameRate') ? current.frameRate : nextDefaults.frameRate,
    targetDuration: dirtyFields.has('targetDuration')
      ? current.targetDuration
      : nextDefaults.targetDuration,
    targetStage: dirtyFields.has('targetStage') ? current.targetStage : nextDefaults.targetStage,
    skipAudio: dirtyFields.has('skipAudio') ? current.skipAudio : nextDefaults.skipAudio,
    qcRequired: dirtyFields.has('qcRequired') ? current.qcRequired : nextDefaults.qcRequired,
    requireApproval: dirtyFields.has('requireApproval')
      ? current.requireApproval
      : nextDefaults.requireApproval,
  }
}
