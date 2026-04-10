import { upsertById } from '../lib/listState.ts'
import type { CreateProjectInput, Project } from '../types/index.ts'

export function buildTemplateProjectInput(
  values: CreateProjectInput,
  templatePrompt: string
): CreateProjectInput {
  if (values.description) {
    return values
  }

  return {
    ...values,
    description: templatePrompt,
  }
}

export function mergeProjectIntoCachedList(
  projects: Project[] | undefined,
  project: Project
): Project[] {
  return upsertById(projects || [], project)
}
