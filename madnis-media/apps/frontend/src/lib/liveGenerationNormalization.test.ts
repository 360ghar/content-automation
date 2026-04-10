import test from 'node:test'
import assert from 'node:assert/strict'

import {
  toPipelineLiveGeneration,
  toProjectDetailsLiveGeneration,
} from './liveGenerationNormalization.ts'

test('toPipelineLiveGeneration preserves lineage fields from snake_case payloads', () => {
  const result = toPipelineLiveGeneration({
    run_id: 'run-123',
    node_id: 'node-456',
    sequence: 7,
    phase: 'asset_generation',
    item_type: 'image',
    item_id: 'asset-1',
    item_name: 'Hero frame',
    status: 'generating',
    progress: 42,
    visibility: 'debug',
  })

  assert.deepEqual(result, {
    key: 'asset_generation:image:asset-1',
    run_id: 'run-123',
    node_id: 'node-456',
    sequence: 7,
    phase: 'asset_generation',
    item_type: 'image',
    item_id: 'asset-1',
    item_name: 'Hero frame',
    status: 'generating',
    progress: 42,
    prompt_text: undefined,
    stream_text: undefined,
    output_url: undefined,
    thumbnail_url: undefined,
    metadata: undefined,
    started_at: undefined,
    updated_at: result.updated_at,
    shot_id: undefined,
    shot_index: undefined,
    total_shots: undefined,
    label: undefined,
    visibility: 'debug',
  })
  assert.match(result.updated_at ?? '', /^\d{4}-\d{2}-\d{2}T/)
})

test('toProjectDetailsLiveGeneration accepts camelCase payload aliases', () => {
  const result = toProjectDetailsLiveGeneration({
    key: 'custom-key',
    runId: 'run-abc',
    nodeId: 'node-def',
    sequence: 3,
    phase: 'video_generation',
    itemType: 'video',
    itemId: 'shot-22',
    itemName: 'Shot 22',
    status: 'queued',
    progress: 0.25,
    streamText: 'Rendering',
    shotId: 'shot-22',
    shotIndex: 21,
    totalShots: 30,
    visibility: 'default',
  })

  assert.deepEqual(result, {
    key: 'custom-key',
    runId: 'run-abc',
    nodeId: 'node-def',
    sequence: 3,
    phase: 'video_generation',
    itemType: 'video',
    itemId: 'shot-22',
    itemName: 'Shot 22',
    status: 'queued',
    progress: 0.25,
    promptText: undefined,
    streamText: 'Rendering',
    outputUrl: undefined,
    thumbnailUrl: undefined,
    metadata: undefined,
    startedAt: undefined,
    updatedAt: result.updatedAt,
    shotId: 'shot-22',
    shotIndex: 21,
    totalShots: 30,
    label: undefined,
    visibility: 'default',
  })
  assert.match(result.updatedAt ?? '', /^\d{4}-\d{2}-\d{2}T/)
})
