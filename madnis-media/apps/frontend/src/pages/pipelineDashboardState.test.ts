import test from 'node:test'
import assert from 'node:assert/strict'

import { PipelineStatus } from '@madnis-media/shared'

import {
  getCurrentPhaseDisplayStatus,
  getPipelinePhaseBadgeLabel,
  getPipelinePrimaryActionState,
  isPausedLikePipelineStatus,
} from './pipelineDashboardState.ts'

test('getPipelinePrimaryActionState enables pause and resume only for active pipeline states', () => {
  assert.deepEqual(getPipelinePrimaryActionState(PipelineStatus.RUNNING), {
    disabled: false,
    label: 'Pause Pipeline',
  })
  assert.deepEqual(getPipelinePrimaryActionState(PipelineStatus.PAUSED), {
    disabled: false,
    label: 'Resume Pipeline',
  })
  assert.deepEqual(getPipelinePrimaryActionState(PipelineStatus.CHECKPOINT), {
    disabled: true,
    label: 'Awaiting Review',
  })
  assert.deepEqual(getPipelinePrimaryActionState(PipelineStatus.STAGE_COMPLETE), {
    disabled: true,
    label: 'Awaiting Stage Review',
  })
  assert.deepEqual(getPipelinePrimaryActionState(PipelineStatus.SCOPE_REACHED), {
    disabled: true,
    label: 'Scope Reached',
  })
})

test('getPipelinePhaseBadgeLabel reflects paused, checkpoint, and failed states clearly', () => {
  assert.equal(
    getPipelinePhaseBadgeLabel(PipelineStatus.PAUSED, 'Frame Generation'),
    'Frame Generation (Paused)'
  )
  assert.equal(
    getPipelinePhaseBadgeLabel(PipelineStatus.CHECKPOINT, 'Script'),
    'Script (Awaiting review)'
  )
  assert.equal(
    getPipelinePhaseBadgeLabel(PipelineStatus.STAGE_COMPLETE, 'Asset Generation'),
    'Asset Generation (Stage complete)'
  )
  assert.equal(
    getPipelinePhaseBadgeLabel(PipelineStatus.SCOPE_REACHED, 'Video Generation'),
    'Video Generation (Scope reached)'
  )
  assert.equal(getPipelinePhaseBadgeLabel(PipelineStatus.FAILED, 'Video'), 'Failed')
})

test('boundary statuses are treated as paused-like states with completed current phases', () => {
  assert.equal(isPausedLikePipelineStatus(PipelineStatus.STAGE_COMPLETE), true)
  assert.equal(isPausedLikePipelineStatus(PipelineStatus.SCOPE_REACHED), true)
  assert.equal(getCurrentPhaseDisplayStatus(PipelineStatus.STAGE_COMPLETE), 'completed')
  assert.equal(getCurrentPhaseDisplayStatus(PipelineStatus.SCOPE_REACHED), 'completed')
})