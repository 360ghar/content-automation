import test from 'node:test'
import assert from 'node:assert/strict'

import { PipelineStatus } from '@madnis-media/shared'

import {
  getPipelinePhaseBadgeLabel,
  getPipelinePrimaryActionState,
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
  assert.equal(getPipelinePhaseBadgeLabel(PipelineStatus.FAILED, 'Video'), 'Failed')
})