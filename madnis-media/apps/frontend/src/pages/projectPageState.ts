interface ProjectSnapshot {
  id: string
  updated_at?: string
}

export function shouldSyncCurrentProject(
  queryProject: ProjectSnapshot | null,
  storeProject: ProjectSnapshot | null
): boolean {
  if (!queryProject) return false
  if (!storeProject) return true
  if (queryProject.id !== storeProject.id) return true
  return (queryProject.updated_at || '') !== (storeProject.updated_at || '')
}

export function shouldResetPipelineProjectId(
  nextProjectId: string | null,
  currentProjectId: string | null
): boolean {
  return nextProjectId !== currentProjectId
}

export function shouldSeedWelcomeConversation(
  isNewProjectRoute: boolean,
  hasSeededWelcome: boolean
): boolean {
  return isNewProjectRoute && !hasSeededWelcome
}

export function shouldClearCheckpoint(
  currentCheckpointPhase: string | null,
  nextCheckpointPhase: string | null
): boolean {
  return currentCheckpointPhase !== null && nextCheckpointPhase === null
}

export function shouldSyncEditedTitle(
  nextTitle: string,
  currentTitle: string
): boolean {
  return nextTitle !== currentTitle
}
