import './testSetup.ts'
import test from 'node:test'
import assert from 'node:assert/strict'

import { supabase } from '../lib/supabase.ts'
import { authService } from './authService.ts'
import { api, ApiClientError } from './api.ts'

test('logout notifies the backend before clearing the local supabase session', async (t) => {
  const apiClient = api as unknown as {
    post: <T>(endpoint: string) => Promise<T>
  }
  const authClient = supabase.auth as unknown as {
    signOut: () => Promise<{ error: Error | null }>
  }

  const originalPost = apiClient.post
  const originalSignOut = authClient.signOut
  const calls: string[] = []

  apiClient.post = async <T>(endpoint: string) => {
    calls.push(`backend:${endpoint}`)
    return undefined as T
  }
  authClient.signOut = async () => {
    calls.push('supabase:signOut')
    return { error: null }
  }

  t.after(() => {
    apiClient.post = originalPost
    authClient.signOut = originalSignOut
  })

  await authService.logout()

  assert.deepEqual(calls, ['backend:/auth/logout', 'supabase:signOut'])
})

test('logout tolerates an already-expired backend session and still clears the local session', async (t) => {
  const apiClient = api as unknown as {
    post: <T>(endpoint: string) => Promise<T>
  }
  const authClient = supabase.auth as unknown as {
    signOut: () => Promise<{ error: Error | null }>
  }

  const originalPost = apiClient.post
  const originalSignOut = authClient.signOut
  let signOutCalls = 0

  apiClient.post = async () => {
    throw new ApiClientError('Unauthorized', 401)
  }
  authClient.signOut = async () => {
    signOutCalls += 1
    return { error: null }
  }

  t.after(() => {
    apiClient.post = originalPost
    authClient.signOut = originalSignOut
  })

  await authService.logout()

  assert.equal(signOutCalls, 1)
})
