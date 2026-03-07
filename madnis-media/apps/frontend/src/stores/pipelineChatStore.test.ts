import test from 'node:test'
import assert from 'node:assert/strict'

import {
  resolveArtifactTextContent,
  usePipelineChatStore,
} from './pipelineChatStore.ts'

test('resolveArtifactTextContent prefers preview_text then full_text then content', () => {
  assert.equal(
    resolveArtifactTextContent({
      preview_text: 'Preview wins',
      full_text: 'Full text',
      content: 'Fallback content',
    }),
    'Preview wins'
  )

  assert.equal(
    resolveArtifactTextContent({
      full_text: 'Full text',
      content: 'Fallback content',
    }),
    'Full text'
  )

  assert.equal(
    resolveArtifactTextContent({
      content: 'Fallback content',
    }),
    'Fallback content'
  )
})

test('upsertTextStreamEntry updates an existing artifact entry instead of duplicating it', () => {
  usePipelineChatStore.getState().reset()

  usePipelineChatStore.getState().upsertTextStreamEntry({
    artifactId: 'artifact-1',
    phase: 'ideation',
    content: 'First preview',
    isStreaming: true,
    timestamp: '2026-03-07T10:00:00.000Z',
  })
  usePipelineChatStore.getState().upsertTextStreamEntry({
    artifactId: 'artifact-1',
    phase: 'ideation',
    content: 'Updated preview',
    isStreaming: true,
    timestamp: '2026-03-07T10:00:01.000Z',
  })

  const entries = usePipelineChatStore.getState().entries
  assert.equal(entries.length, 1)
  assert.equal(entries[0]?.artifactId, 'artifact-1')
  assert.equal(entries[0]?.content, 'Updated preview')
  assert.equal(entries[0]?.isStreaming, true)
})

test('completeStream marks an upserted artifact entry as finished', () => {
  usePipelineChatStore.getState().reset()

  usePipelineChatStore.getState().upsertTextStreamEntry({
    artifactId: 'artifact-2',
    phase: 'script_generation',
    content: 'Building structure',
    isStreaming: true,
    timestamp: '2026-03-07T10:00:00.000Z',
  })

  usePipelineChatStore.getState().completeStream('artifact-2')

  const entries = usePipelineChatStore.getState().entries
  assert.equal(entries.length, 1)
  assert.equal(entries[0]?.artifactId, 'artifact-2')
  assert.equal(entries[0]?.isStreaming, false)
})
