export interface ProjectDetailsArtifactDeltaAction {
  type: 'artifact_delta'
  artifactId: string
  delta: string
  updatedAt?: string
}

export interface ProjectDetailsDeltaBufferState {
  byArtifactId: Record<string, { delta: string; updatedAt?: string }>
}

export function createProjectDetailsDeltaBuffer(): ProjectDetailsDeltaBufferState {
  return { byArtifactId: {} }
}

export function queueProjectDetailsArtifactDelta(
  buffer: ProjectDetailsDeltaBufferState,
  action: Omit<ProjectDetailsArtifactDeltaAction, 'type'>
): ProjectDetailsDeltaBufferState {
  const existing = buffer.byArtifactId[action.artifactId]
  return {
    byArtifactId: {
      ...buffer.byArtifactId,
      [action.artifactId]: {
        delta: `${existing?.delta || ''}${action.delta}`,
        updatedAt: action.updatedAt || existing?.updatedAt,
      },
    },
  }
}

export function flushProjectDetailsDeltaBuffer(buffer: ProjectDetailsDeltaBufferState): {
  actions: ProjectDetailsArtifactDeltaAction[]
  buffer: ProjectDetailsDeltaBufferState
} {
  return {
    actions: Object.entries(buffer.byArtifactId).map(([artifactId, payload]) => ({
      type: 'artifact_delta' as const,
      artifactId,
      delta: payload.delta,
      updatedAt: payload.updatedAt,
    })),
    buffer: createProjectDetailsDeltaBuffer(),
  }
}
