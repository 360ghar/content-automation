import test from 'node:test'
import assert from 'node:assert/strict'

import {
  hasSessionToken,
  shouldShowAuthBootstrapLoader,
  resolveVerificationEmail,
} from './authRoutingState.ts'

test('hasSessionToken returns true only when access token is present', () => {
  assert.equal(hasSessionToken(null), false)
  assert.equal(hasSessionToken({ access_token: '' }), false)
  assert.equal(hasSessionToken({ access_token: 'token' }), true)
})

test('shouldShowAuthBootstrapLoader gates loading to token-backed session resolution', () => {
  assert.equal(
    shouldShowAuthBootstrapLoader({ hasToken: true, isLoading: false, isResolved: false }),
    true
  )
  assert.equal(
    shouldShowAuthBootstrapLoader({ hasToken: true, isLoading: true, isResolved: true }),
    true
  )
  assert.equal(
    shouldShowAuthBootstrapLoader({ hasToken: false, isLoading: true, isResolved: false }),
    false
  )
  assert.equal(
    shouldShowAuthBootstrapLoader({ hasToken: true, isLoading: false, isResolved: true }),
    false
  )
})

test('resolveVerificationEmail prefers pending store state and falls back to route state', () => {
  assert.equal(
    resolveVerificationEmail({
      pendingVerificationEmail: 'pending@example.com',
      routeStateEmail: 'route@example.com',
    }),
    'pending@example.com'
  )

  assert.equal(
    resolveVerificationEmail({
      pendingVerificationEmail: null,
      routeStateEmail: 'route@example.com',
    }),
    'route@example.com'
  )

  assert.equal(
    resolveVerificationEmail({
      pendingVerificationEmail: '   ',
      routeStateEmail: '',
    }),
    ''
  )
})
