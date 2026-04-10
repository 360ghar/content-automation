import assert from 'node:assert/strict'
import test from 'node:test'

import { normalizeProject } from './projectNormalization.ts'

test('normalizeProject preserves returned config payloads', () => {
  const project = normalizeProject({
    id: 'project-1',
    name: 'Config project',
    status: 'draft',
    created_at: '2026-03-13T00:00:00.000Z',
    updated_at: '2026-03-13T00:00:00.000Z',
    config: {
      aspect_ratio: '9:16',
      target_resolution: '4k',
      frame_rate: 30,
      target_stage: 'videos',
      skip_audio: true,
      qc_required: true,
      require_approval: false,
    },
  })

  assert.deepEqual(project.config, {
    aspect_ratio: '9:16',
    target_resolution: '4k',
    frame_rate: 30,
    target_stage: 'videos',
    skip_audio: true,
    qc_required: true,
    require_approval: false,
  })
})

test('normalizeProject keeps dashboard summary fields when present', () => {
  const project = normalizeProject({
    id: 'project-2',
    name: 'Summary project',
    status: 'draft',
    created_at: '2026-03-13T00:00:00.000Z',
    updated_at: '2026-03-13T00:00:00.000Z',
    thumbnail_url: 'https://example.com/thumb.png',
    shots_count: 12,
    assets_count: 34,
  })

  assert.equal(project.thumbnail_url, 'https://example.com/thumb.png')
  assert.equal(project.shots_count, 12)
  assert.equal(project.assets_count, 34)
})
