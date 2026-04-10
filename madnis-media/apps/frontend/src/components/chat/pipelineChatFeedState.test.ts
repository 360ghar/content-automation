import test from 'node:test'
import assert from 'node:assert/strict'

import { buildPipelineChatScrollKey } from './pipelineChatFeedState.ts'

test('pipeline chat scroll key changes when streaming content grows', () => {
  const before = buildPipelineChatScrollKey([
    {
      id: 'entry-1',
      content: 'Generating',
      isStreaming: true,
      timestamp: '2026-03-08T10:00:00.000Z',
    },
  ])

  const after = buildPipelineChatScrollKey([
    {
      id: 'entry-1',
      content: 'Generating more detail',
      isStreaming: true,
      timestamp: '2026-03-08T10:00:01.000Z',
    },
  ])

  assert.notEqual(before, after)
})

test('pipeline chat scroll key stays stable for identical snapshots', () => {
  const entries = [
    {
      id: 'entry-1',
      content: 'Done',
      isStreaming: false,
      timestamp: '2026-03-08T10:00:00.000Z',
    },
  ]

  assert.equal(buildPipelineChatScrollKey(entries), buildPipelineChatScrollKey(entries))
})
