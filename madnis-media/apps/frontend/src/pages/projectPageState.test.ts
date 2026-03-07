import test from 'node:test'
import assert from 'node:assert/strict'

import {
  shouldClearCheckpoint,
  shouldResetPipelineProjectId,
  shouldSeedWelcomeConversation,
  shouldSyncCurrentProject,
  shouldSyncEditedTitle,
} from './projectPageState'

test('should sync current project when store is empty', () => {
  assert.equal(
    shouldSyncCurrentProject(
      { id: 'project-1', updated_at: '2026-03-06T10:00:00Z' },
      null
    ),
    true
  )
})

test('should not sync current project when id and updated_at match', () => {
  assert.equal(
    shouldSyncCurrentProject(
      { id: 'project-1', updated_at: '2026-03-06T10:00:00Z' },
      { id: 'project-1', updated_at: '2026-03-06T10:00:00Z' }
    ),
    false
  )
})

test('should reset pipeline project id only when the value changes', () => {
  assert.equal(shouldResetPipelineProjectId('project-1', 'project-1'), false)
  assert.equal(shouldResetPipelineProjectId('project-1', null), true)
})

test('should seed the welcome conversation once per /project/new entry', () => {
  assert.equal(shouldSeedWelcomeConversation(true, false), true)
  assert.equal(shouldSeedWelcomeConversation(true, true), false)
  assert.equal(shouldSeedWelcomeConversation(false, false), false)
})

test('should only clear checkpoint state when one exists and no phase remains', () => {
  assert.equal(shouldClearCheckpoint(null, null), false)
  assert.equal(shouldClearCheckpoint('ideation', null), true)
  assert.equal(shouldClearCheckpoint('ideation', 'ideation'), false)
})

test('should sync edited title only when it differs from current input', () => {
  assert.equal(shouldSyncEditedTitle('Project A', 'Project A'), false)
  assert.equal(shouldSyncEditedTitle('Project B', 'Project A'), true)
})
