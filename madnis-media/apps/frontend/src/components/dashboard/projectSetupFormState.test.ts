import test from 'node:test'
import assert from 'node:assert/strict'

import type { ProjectConfig } from '@madnis-media/shared'

import {
  applyProjectSetupDefaults,
  createProjectSetupDraft,
} from './projectSetupFormState.ts'

const baseConfig: ProjectConfig = {
  aspect_ratio: '16:9',
  target_resolution: '1080p',
  frame_rate: 24,
  target_stage: 'assembly',
  skip_audio: false,
  qc_required: false,
  require_approval: false,
}

test('createProjectSetupDraft normalizes config values into form state', () => {
  const draft = createProjectSetupDraft({
    ...baseConfig,
    target_duration: 45,
  })

  assert.deepEqual(draft, {
    aspectRatio: '16:9',
    resolution: '1080p',
    frameRate: '24',
    targetDuration: '45',
    targetStage: 'assembly',
    skipAudio: false,
    qcRequired: false,
    requireApproval: false,
  })
})

test('applyProjectSetupDefaults preserves dirty fields while hydrating untouched defaults', () => {
  const current = {
    aspectRatio: '1:1',
    resolution: '720p',
    frameRate: '60',
    targetDuration: '90',
    targetStage: 'scripts',
    skipAudio: true,
    qcRequired: false,
    requireApproval: false,
  }

  const next = applyProjectSetupDefaults(
    current,
    {
      aspect_ratio: '9:16',
      target_resolution: '4k',
      frame_rate: 30,
      target_duration: 30,
      target_stage: 'videos',
      skip_audio: false,
      qc_required: true,
      require_approval: true,
    },
    new Set(['resolution', 'targetStage', 'skipAudio'])
  )

  assert.deepEqual(next, {
    aspectRatio: '9:16',
    resolution: '720p',
    frameRate: '30',
    targetDuration: '30',
    targetStage: 'scripts',
    skipAudio: true,
    qcRequired: true,
    requireApproval: true,
  })
})
