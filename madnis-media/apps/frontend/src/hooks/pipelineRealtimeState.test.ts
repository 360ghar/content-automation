import test from 'node:test'
import assert from 'node:assert/strict'

import { PipelineStatus } from '@madnis-media/shared'

import {
  isBoundaryPipelineStatus,
  isTerminalPipelineStatus,
  normalizePipelineProgress,
  shouldClearLiveGenerationsFromSeed,
} from './pipelineRealtimeState.ts'

const activeLiveGeneration = {
  item_id: 'asset-1',
  item_name: 'Asset 1',
  item_type: 'asset',
  key: 'asset-1',
  phase: 'asset_generation',
  progress: 25,
  status: 'running',
}

test('normalizePipelineProgress converts fractional progress into percentages', () => {
  assert.equal(normalizePipelineProgress(0.42), 42)
  assert.equal(normalizePipelineProgress(42), 42)
})

test('normalizePipelineProgress clamps invalid values into a safe range', () => {
  assert.equal(normalizePipelineProgress(-5), 0)
  assert.equal(normalizePipelineProgress(250), 100)
  assert.equal(normalizePipelineProgress('not-a-number'), 0)
})

test('isTerminalPipelineStatus only flags completed, failed, and cancelled states', () => {
  assert.equal(isTerminalPipelineStatus(PipelineStatus.COMPLETED), true)
  assert.equal(isTerminalPipelineStatus(PipelineStatus.FAILED), true)
  assert.equal(isTerminalPipelineStatus(PipelineStatus.CANCELLED), true)
  assert.equal(isTerminalPipelineStatus(PipelineStatus.RUNNING), false)
  assert.equal(isTerminalPipelineStatus(PipelineStatus.CHECKPOINT), false)
})

test('isBoundaryPipelineStatus flags stage_complete and scope_reached as boundary states', () => {
  assert.equal(isBoundaryPipelineStatus(PipelineStatus.STAGE_COMPLETE), true)
  assert.equal(isBoundaryPipelineStatus(PipelineStatus.SCOPE_REACHED), true)
  assert.equal(isBoundaryPipelineStatus(PipelineStatus.RUNNING), false)
})

test('shouldClearLiveGenerationsFromSeed clears transient items for paused or terminal seeds', () => {
  assert.equal(
    shouldClearLiveGenerationsFromSeed({
      status: PipelineStatus.PAUSED,
      live_generations: [],
    }),
    true
  )
  assert.equal(
    shouldClearLiveGenerationsFromSeed({
      status: PipelineStatus.COMPLETED,
      live_generations: undefined,
    }),
    true
  )
  assert.equal(
    shouldClearLiveGenerationsFromSeed({
      status: PipelineStatus.STAGE_COMPLETE,
      live_generations: [],
    }),
    true
  )
  assert.equal(
    shouldClearLiveGenerationsFromSeed({
      status: PipelineStatus.SCOPE_REACHED,
      live_generations: undefined,
    }),
    true
  )
})

test('shouldClearLiveGenerationsFromSeed preserves active live items while running', () => {
  assert.equal(
    shouldClearLiveGenerationsFromSeed({
      status: PipelineStatus.RUNNING,
      live_generations: [],
    }),
    false
  )
  assert.equal(
    shouldClearLiveGenerationsFromSeed({
      status: PipelineStatus.CHECKPOINT,
      live_generations: [activeLiveGeneration],
    }),
    false
  )
})