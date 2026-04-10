import type { Project, ProjectConfig, ProjectStatus } from '@madnis-media/shared'

type NormalizedProject = Project & {
  thumbnail_url?: string
  shots_count?: number
  assets_count?: number
  master_script?: Record<string, unknown>
}

export function normalizeProject(raw: Record<string, unknown>): NormalizedProject {
  const project: NormalizedProject = {
    id: String(raw.id || ''),
    name: String(raw.name || ''),
    description: (raw.description as string | null) ?? null,
    status: String(raw.status || 'draft') as ProjectStatus,
    created_at: String(raw.created_at || new Date().toISOString()),
    updated_at: String(raw.updated_at || new Date().toISOString()),
  }

  if (typeof raw.thumbnail_url === 'string' && raw.thumbnail_url) {
    project.thumbnail_url = raw.thumbnail_url
  }

  if (typeof raw.shots_count === 'number') {
    project.shots_count = raw.shots_count
  }

  if (typeof raw.assets_count === 'number') {
    project.assets_count = raw.assets_count
  }

  if (raw.master_script && typeof raw.master_script === 'object') {
    project.master_script = raw.master_script as Record<string, unknown>
  }

  if (raw.config && typeof raw.config === 'object') {
    project.config = raw.config as ProjectConfig
  }

  return project
}
