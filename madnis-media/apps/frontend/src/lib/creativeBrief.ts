import type { CreativeBrief } from '@/components/checkpoints'
import type { CheckpointData, Project } from '@/types'

type RawRecord = Record<string, unknown>

function isRecord(value: unknown): value is RawRecord {
  return typeof value === 'object' && value !== null
}

function readString(value: unknown, fallback: string): string {
  return typeof value === 'string' && value.trim().length > 0 ? value : fallback
}

function formatDuration(value: unknown, fallback: string): string {
  if (typeof value === 'string' && value.trim().length > 0) {
    return value
  }

  if (typeof value === 'number' && Number.isFinite(value)) {
    return `${value}s`
  }

  return fallback
}

function normalizeCharacters(value: unknown): CreativeBrief['mainCharacters'] {
  if (!Array.isArray(value)) {
    return []
  }

  return value.flatMap((entry, index) => {
    if (!isRecord(entry)) {
      return []
    }

    const name = readString(entry.name, '')
    if (!name) {
      return []
    }

    return [{
      id: readString(entry.character_id ?? entry.id, `character-${index + 1}`),
      name,
      role: readString(entry.role, 'supporting'),
      description: readString(entry.description, ''),
    }]
  })
}

function normalizeTechnicalSpecs(value: unknown): CreativeBrief['technicalSpecs'] {
  const specs = isRecord(value) ? value : {}

  return {
    aspectRatio: readString(specs.aspect_ratio ?? specs.aspectRatio, '16:9'),
    frameRate: String(specs.frame_rate ?? specs.frameRate ?? '24'),
    language: readString(specs.language, 'English'),
    resolution: readString(specs.resolution, '1080p'),
  }
}

export function extractCreativeBriefSource(
  checkpointData: CheckpointData | Record<string, unknown> | null,
  project: Project | null,
): unknown {
  const rawCheckpointData = isRecord(checkpointData) ? checkpointData : null
  const decisions = isRecord(rawCheckpointData?.decisions)
    ? rawCheckpointData.decisions
    : rawCheckpointData

  return extractCreativeBriefDecisionData(decisions, project)
}

export function extractCreativeBriefDecisionData(
  decisions: unknown,
  project: Project | null,
): unknown {
  const decisionData = isRecord(decisions) ? decisions : null
  const context = isRecord(decisionData?.context) ? decisionData.context : null
  const resultData = isRecord(decisionData?.result_data) ? decisionData.result_data : null

  return context?.creative_brief ?? resultData?.creative_brief ?? project?.creative_brief ?? null
}

export function normalizeCreativeBrief(
  value: unknown,
  fallback: Partial<CreativeBrief> = {},
): CreativeBrief {
  const brief = isRecord(value) ? value : {}

  return {
    title: readString(brief.title, fallback.title ?? 'Untitled project'),
    logline: readString(brief.logline, fallback.logline ?? 'A new AI generated video concept'),
    mainCharacters: normalizeCharacters(brief.main_characters ?? brief.mainCharacters),
    setting: readString(brief.setting, fallback.setting ?? 'To be refined'),
    visualStyle: readString(brief.visual_tone ?? brief.visualStyle, fallback.visualStyle ?? 'cinematic'),
    duration: formatDuration(brief.target_duration ?? brief.duration, fallback.duration ?? '60s'),
    technicalSpecs: normalizeTechnicalSpecs(brief.technical_specs ?? brief.technicalSpecs),
  }
}