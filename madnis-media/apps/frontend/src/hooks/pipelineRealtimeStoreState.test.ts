import test from 'node:test'
import assert from 'node:assert/strict'

import { PipelinePhase, PipelineStatus } from '@madnis-media/shared'

import { applyPipelineStatusSeed } from './pipelineRealtimeStoreState.ts'

test('pipeline status seed hydrates a single store-owned realtime snapshot', () => {
  const next = applyPipelineStatusSeed(
    {
      currentPhase: null,
      progress: 0,
      checkpointRequired: null,
      pipelineError: null,
      estimatedTimeRemaining: 0,
      totalCost: 0,
      liveGenerations: [],
    },
    {
      project_id: 'project-1',
      current_phase: PipelinePhase.SCRIPT_GENERATION,
      progress: 0.42,
      status: PipelineStatus.RUNNING,
      checkpoint_required: null,
      error_message: null,
      phases: {},
      live_generations: [
        {
          key: 'script_generation:shot_prompt:shot-1',
          phase: 'script_generation',
          item_type: 'shot_prompt',
          item_id: 'shot-1',
          item_name: 'Shot 1',
          status: 'generating',
          progress: 42,
        },
      ],
    }
  )

  assert.equal(next.currentPhase, 'script_generation')
  assert.equal(next.progress, 42)
  assert.equal(next.liveGenerations.length, 1)
  assert.equal(next.liveGenerations[0]?.item_id, 'shot-1')
})
