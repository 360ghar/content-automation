import test from 'node:test'
import assert from 'node:assert/strict'

import type { LivePacket, ProjectArtifact } from '../components/pipeline/types.ts'
import {
  createProjectDetailsRealtimeState,
  projectDetailsRealtimeReducer,
} from './projectDetailsRealtime.ts'

function createArtifact(overrides: Partial<ProjectArtifact> = {}): ProjectArtifact {
  return {
    id: overrides.id || 'artifact-1',
    phase: overrides.phase || 'script_generation',
    sourceType: overrides.sourceType || 'phase',
    sourceId: overrides.sourceId || 'shot-expansion',
    artifactKind: overrides.artifactKind || 'text_stream',
    title: overrides.title || 'Refining beats and shot details',
    status: overrides.status || 'generating',
    createdAt: overrides.createdAt || '2026-03-07T10:00:00.000Z',
    updatedAt: overrides.updatedAt || '2026-03-07T10:00:00.000Z',
    previewText: overrides.previewText,
    fullText: overrides.fullText,
    url: overrides.url,
    thumbnailUrl: overrides.thumbnailUrl,
    mimeType: overrides.mimeType,
    metadata: overrides.metadata || {},
    parentArtifactId: overrides.parentArtifactId,
  }
}

function createLivePacket(overrides: Partial<LivePacket> = {}): LivePacket {
  return {
    currentPhase: overrides.currentPhase ?? 'script_generation',
    overallProgress: overrides.overallProgress ?? 33,
    liveGenerations: overrides.liveGenerations ?? [],
    artifacts: overrides.artifacts ?? [],
  }
}

test('artifact deltas append text and auto-follow the latest artifact', () => {
  const initialState = createProjectDetailsRealtimeState(
    createLivePacket({
      artifacts: [
        createArtifact({
          id: 'artifact-1',
          fullText: 'Expanding shot list',
          previewText: 'Expanding shot list',
        }),
      ],
    })
  )

  const nextState = projectDetailsRealtimeReducer(initialState, {
    type: 'artifact_delta',
    artifactId: 'artifact-1',
    delta: ' with character detail',
    updatedAt: '2026-03-07T10:00:01.000Z',
  })

  assert.equal(nextState.selection?.type, 'artifact')
  assert.equal(nextState.selection?.id, 'artifact-1')
  assert.equal(nextState.isSelectionPinned, false)
  assert.equal(nextState.livePacket.artifacts[0]?.fullText, 'Expanding shot list with character detail')
  assert.match(nextState.livePacket.artifacts[0]?.previewText || '', /character detail$/)
})

test('manual selection stays pinned when newer artifacts arrive', () => {
  const initialState = createProjectDetailsRealtimeState(
    createLivePacket({
      artifacts: [
        createArtifact({ id: 'artifact-1', updatedAt: '2026-03-07T10:00:00.000Z' }),
        createArtifact({ id: 'artifact-2', updatedAt: '2026-03-07T10:00:01.000Z' }),
      ],
    })
  )

  const manuallySelected = projectDetailsRealtimeReducer(initialState, {
    type: 'select',
    selection: { type: 'artifact', id: 'artifact-1' },
  })

  const nextState = projectDetailsRealtimeReducer(manuallySelected, {
    type: 'artifact_upsert',
    artifact: createArtifact({
      id: 'artifact-3',
      updatedAt: '2026-03-07T10:00:02.000Z',
      title: 'Newest artifact',
    }),
  })

  assert.equal(nextState.isSelectionPinned, true)
  assert.deepEqual(nextState.selection, { type: 'artifact', id: 'artifact-1' })
  assert.equal(nextState.livePacket.artifacts[0]?.id, 'artifact-3')
})

test('resume auto-follow jumps back to the newest artifact', () => {
  const initialState = createProjectDetailsRealtimeState(
    createLivePacket({
      artifacts: [
        createArtifact({ id: 'artifact-1', updatedAt: '2026-03-07T10:00:00.000Z' }),
        createArtifact({ id: 'artifact-2', updatedAt: '2026-03-07T10:00:03.000Z' }),
      ],
    })
  )

  const manuallySelected = projectDetailsRealtimeReducer(initialState, {
    type: 'select',
    selection: { type: 'artifact', id: 'artifact-1' },
  })

  const resumed = projectDetailsRealtimeReducer(manuallySelected, {
    type: 'resume_auto_follow',
  })

  assert.equal(resumed.isSelectionPinned, false)
  assert.deepEqual(resumed.selection, { type: 'artifact', id: 'artifact-2' })
})

test('artifact upserts dedupe replayed websocket events by artifact id', () => {
  const initialState = createProjectDetailsRealtimeState(
    createLivePacket({
      artifacts: [
        createArtifact({
          id: 'artifact-1',
          title: 'Original title',
          updatedAt: '2026-03-07T10:00:00.000Z',
        }),
      ],
    })
  )

  const nextState = projectDetailsRealtimeReducer(initialState, {
    type: 'artifact_upsert',
    artifact: createArtifact({
      id: 'artifact-1',
      title: 'Replayed artifact',
      updatedAt: '2026-03-07T10:00:02.000Z',
    }),
  })

  assert.equal(nextState.livePacket.artifacts.length, 1)
  assert.equal(nextState.livePacket.artifacts[0]?.title, 'Replayed artifact')
  assert.equal(nextState.livePacket.artifacts[0]?.updatedAt, '2026-03-07T10:00:02.000Z')
})

test('reset clears stale realtime artifacts when switching projects', () => {
  const initialState = createProjectDetailsRealtimeState(
    createLivePacket({
      currentPhase: 'video_generation',
      overallProgress: 88,
      artifacts: [
        createArtifact({
          id: 'artifact-1',
          updatedAt: '2026-03-07T10:00:00.000Z',
        }),
      ],
    })
  )

  const nextState = projectDetailsRealtimeReducer(initialState, {
    type: 'reset',
    livePacket: createLivePacket({
      currentPhase: 'ideation',
      overallProgress: 0,
      artifacts: [],
    }),
  })

  assert.equal(nextState.livePacket.currentPhase, 'ideation')
  assert.equal(nextState.livePacket.overallProgress, 0)
  assert.equal(nextState.livePacket.artifacts.length, 0)
  assert.equal(nextState.selection, null)
  assert.equal(nextState.isSelectionPinned, false)
})
