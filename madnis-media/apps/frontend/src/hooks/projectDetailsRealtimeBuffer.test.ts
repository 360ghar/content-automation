import test from 'node:test'
import assert from 'node:assert/strict'

import {
  createProjectDetailsDeltaBuffer,
  flushProjectDetailsDeltaBuffer,
  queueProjectDetailsArtifactDelta,
} from './projectDetailsRealtimeBuffer.ts'

test('project details delta buffer coalesces repeated chunks before flush', () => {
  const buffered = queueProjectDetailsArtifactDelta(
    queueProjectDetailsArtifactDelta(
      createProjectDetailsDeltaBuffer(),
      { artifactId: 'artifact-1', delta: 'A', updatedAt: '2026-03-08T10:00:00.000Z' }
    ),
    { artifactId: 'artifact-1', delta: ' cinematic opening', updatedAt: '2026-03-08T10:00:01.000Z' }
  )

  const flushed = flushProjectDetailsDeltaBuffer(buffered)

  assert.deepEqual(flushed.actions, [
    {
      type: 'artifact_delta',
      artifactId: 'artifact-1',
      delta: 'A cinematic opening',
      updatedAt: '2026-03-08T10:00:01.000Z',
    },
  ])
  assert.deepEqual(flushed.buffer.byArtifactId, {})
})
