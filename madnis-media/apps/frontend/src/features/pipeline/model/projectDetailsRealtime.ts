import type {
  ArtifactInspectorSelection,
  LiveGeneration,
  LivePacket,
  ProjectArtifact,
} from '@madnis-media/contracts'

export interface ProjectDetailsRealtimeState {
  livePacket: LivePacket
  selection: ArtifactInspectorSelection | null
  isSelectionPinned: boolean
}

export type ProjectDetailsRealtimeAction =
  | { type: 'hydrate'; livePacket: LivePacket }
  | { type: 'reset'; livePacket: LivePacket }
  | { type: 'phase_changed'; phase: string | null | undefined }
  | { type: 'progress_changed'; progress: number }
  | { type: 'live_generation'; generation: LiveGeneration }
  | { type: 'artifact_upsert'; artifact: ProjectArtifact }
  | { type: 'artifact_delta'; artifactId: string; delta: string; updatedAt?: string }
  | { type: 'artifact_complete'; artifact: ProjectArtifact }
  | { type: 'select'; selection: ArtifactInspectorSelection }
  | { type: 'resume_auto_follow' }

function sortByTimestamp<T extends { updatedAt?: string; createdAt?: string }>(items: T[]): T[] {
  return [...items].sort((left, right) => {
    const leftTimestamp = String(left.updatedAt || left.createdAt || '')
    const rightTimestamp = String(right.updatedAt || right.createdAt || '')
    return rightTimestamp.localeCompare(leftTimestamp)
  })
}

function mergeLiveGeneration(
  current: LiveGeneration[],
  incoming: LiveGeneration
): LiveGeneration[] {
  const byKey = new Map(current.map((item) => [item.key, item]))
  const existing = byKey.get(incoming.key)
  byKey.set(incoming.key, {
    ...(existing || {}),
    ...incoming,
  })

  return [...byKey.values()].sort((left, right) =>
    String(right.updatedAt || right.startedAt || '').localeCompare(
      String(left.updatedAt || left.startedAt || '')
    )
  )
}

function mergeArtifact(current: ProjectArtifact[], incoming: ProjectArtifact): ProjectArtifact[] {
  const byId = new Map(current.map((artifact) => [artifact.id, artifact]))
  const existing = byId.get(incoming.id)
  byId.set(incoming.id, {
    ...(existing || {}),
    ...incoming,
    metadata: {
      ...((existing?.metadata || {}) as Record<string, unknown>),
      ...(incoming.metadata || {}),
    },
  })

  return sortByTimestamp([...byId.values()])
}

function latestArtifactSelection(artifacts: ProjectArtifact[]): ArtifactInspectorSelection | null {
  const latestArtifact = sortByTimestamp(artifacts)[0]
  return latestArtifact ? { type: 'artifact', id: latestArtifact.id } : null
}

function applyAutoFollow(
  state: ProjectDetailsRealtimeState,
  nextArtifacts: ProjectArtifact[]
): ProjectDetailsRealtimeState {
  if (state.isSelectionPinned) {
    return {
      ...state,
      livePacket: {
        ...state.livePacket,
        artifacts: nextArtifacts,
      },
    }
  }

  return {
    ...state,
    livePacket: {
      ...state.livePacket,
      artifacts: nextArtifacts,
    },
    selection: latestArtifactSelection(nextArtifacts),
  }
}

export function createProjectDetailsRealtimeState(
  livePacket: LivePacket
): ProjectDetailsRealtimeState {
  const normalizedLivePacket: LivePacket = {
    currentPhase: livePacket.currentPhase ?? null,
    overallProgress: livePacket.overallProgress || 0,
    liveGenerations: sortByTimestamp(livePacket.liveGenerations || []),
    artifacts: sortByTimestamp(livePacket.artifacts || []),
  }

  return {
    livePacket: normalizedLivePacket,
    selection: latestArtifactSelection(normalizedLivePacket.artifacts),
    isSelectionPinned: false,
  }
}

export function projectDetailsRealtimeReducer(
  state: ProjectDetailsRealtimeState,
  action: ProjectDetailsRealtimeAction
): ProjectDetailsRealtimeState {
  switch (action.type) {
    case 'hydrate': {
      const hydratedState = createProjectDetailsRealtimeState(action.livePacket)
      return state.isSelectionPinned
        ? {
            ...hydratedState,
            selection: state.selection,
            isSelectionPinned: true,
          }
        : hydratedState
    }
    case 'reset':
      return createProjectDetailsRealtimeState(action.livePacket)
    case 'phase_changed':
      return {
        ...state,
        livePacket: {
          ...state.livePacket,
          currentPhase: action.phase ?? null,
        },
      }
    case 'progress_changed':
      return {
        ...state,
        livePacket: {
          ...state.livePacket,
          overallProgress: action.progress,
        },
      }
    case 'live_generation':
      return {
        ...state,
        livePacket: {
          ...state.livePacket,
          liveGenerations: mergeLiveGeneration(state.livePacket.liveGenerations, action.generation),
        },
      }
    case 'artifact_upsert':
    case 'artifact_complete': {
      const nextArtifacts = mergeArtifact(state.livePacket.artifacts, action.artifact)
      return applyAutoFollow(state, nextArtifacts)
    }
    case 'artifact_delta': {
      const updatedAt = action.updatedAt || new Date().toISOString()
      const existing = state.livePacket.artifacts.find((artifact) => artifact.id === action.artifactId)
      const nextArtifact: ProjectArtifact = {
        id: action.artifactId,
        phase: existing?.phase || String(existing?.metadata.phase || 'unknown'),
        sourceType: existing?.sourceType || 'live_generation',
        sourceId: existing?.sourceId || action.artifactId,
        artifactKind: existing?.artifactKind || 'text_stream',
        title: existing?.title || 'Streaming artifact',
        status: existing?.status || 'generating',
        createdAt: existing?.createdAt || updatedAt,
        updatedAt,
        previewText: `${existing?.fullText || existing?.previewText || ''}${action.delta}`.slice(0, 240),
        fullText: `${existing?.fullText || ''}${action.delta}`,
        url: existing?.url,
        thumbnailUrl: existing?.thumbnailUrl,
        mimeType: existing?.mimeType || 'text/plain',
        metadata: existing?.metadata || {},
        parentArtifactId: existing?.parentArtifactId,
      }
      const nextArtifacts = mergeArtifact(state.livePacket.artifacts, nextArtifact)
      return applyAutoFollow(state, nextArtifacts)
    }
    case 'select':
      return {
        ...state,
        selection: action.selection,
        isSelectionPinned: true,
      }
    case 'resume_auto_follow':
      return {
        ...state,
        selection: latestArtifactSelection(state.livePacket.artifacts),
        isSelectionPinned: false,
      }
    default:
      return state
  }
}
