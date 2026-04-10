import test from 'node:test'
import assert from 'node:assert/strict'

import { ProjectStatus } from '@madnis-media/shared'

import type { CreateProjectInput, Project } from '../types/index.ts'

import {
  buildTemplateProjectInput,
  mergeProjectIntoCachedList,
} from './projectCreationState.ts'

test('buildTemplateProjectInput preserves edited seed prompts', () => {
  const values: CreateProjectInput = {
    name: 'Template Project',
    description: 'Use this rewritten prompt instead',
  }

  const result = buildTemplateProjectInput(values, 'Original template prompt')

  assert.equal(result.description, 'Use this rewritten prompt instead')
})

test('buildTemplateProjectInput falls back to the template prompt when no description is provided', () => {
  const values: CreateProjectInput = {
    name: 'Template Project',
  }

  const result = buildTemplateProjectInput(values, 'Original template prompt')

  assert.equal(result.description, 'Original template prompt')
})

test('mergeProjectIntoCachedList prepends duplicated projects into the cached dashboard list', () => {
  const existing: Project[] = [
    {
      id: 'project-1',
      name: 'Existing Project',
      description: null,
      status: ProjectStatus.DRAFT,
      created_at: '2026-03-13T00:00:00.000Z',
      updated_at: '2026-03-13T00:00:00.000Z',
    },
  ]

  const duplicate: Project = {
    id: 'project-2',
    name: 'Existing Project (Copy)',
    description: null,
    status: ProjectStatus.DRAFT,
    created_at: '2026-03-13T00:01:00.000Z',
    updated_at: '2026-03-13T00:01:00.000Z',
  }

  const next = mergeProjectIntoCachedList(existing, duplicate)

  assert.equal(next[0]?.id, 'project-2')
  assert.equal(next[1]?.id, 'project-1')
})
