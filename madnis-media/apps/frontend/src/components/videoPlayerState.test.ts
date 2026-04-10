import test from 'node:test'
import assert from 'node:assert/strict'

import { shouldCommitDisplayedTimeUpdate } from './videoPlayerState.ts'

test('video player skips frequent display updates inside the throttle window', () => {
  assert.equal(
    shouldCommitDisplayedTimeUpdate({
      lastCommittedAtMs: 1000,
      nowMs: 1100,
      previousTimeSeconds: 5.0,
      nextTimeSeconds: 5.1,
      durationSeconds: 20,
    }),
    false
  )
})

test('video player commits updates after the throttle window elapses', () => {
  assert.equal(
    shouldCommitDisplayedTimeUpdate({
      lastCommittedAtMs: 1000,
      nowMs: 1300,
      previousTimeSeconds: 5.0,
      nextTimeSeconds: 5.1,
      durationSeconds: 20,
    }),
    true
  )
})

test('video player commits immediately when playback reaches the end', () => {
  assert.equal(
    shouldCommitDisplayedTimeUpdate({
      lastCommittedAtMs: 1000,
      nowMs: 1100,
      previousTimeSeconds: 19.8,
      nextTimeSeconds: 20,
      durationSeconds: 20,
    }),
    true
  )
})
