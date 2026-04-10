import './testSetup.ts'
import test from 'node:test'
import assert from 'node:assert/strict'

import { api, resetApiStateForTests } from './api.ts'
import { useAuthStore } from '../stores/authStore.ts'
import type { Session, User } from '../types/index.ts'

function createUser(): User {
  return {
    id: 'user',
    email: 'user@example.com',
    full_name: 'User',
    avatar_url: null,
    created_at: '2026-03-17T00:00:00Z',
    updated_at: '2026-03-17T00:00:00Z',
  }
}

const createSession = (): Session => ({
  access_token: 'old-token',
  refresh_token: 'refresh-token',
  expires_at: Math.floor(Date.now() / 1000) + 1000,
  user: createUser(),
})

function getFetchUrl(input: string | URL | Request): string {
  if (typeof input === 'string') {
    return input
  }
  if (input instanceof URL) {
    return input.toString()
  }
  return input.url
}

function resetStore() {
  resetApiStateForTests()
  useAuthStore.setState({
    user: null,
    session: null,
    isAuthenticated: false,
    isRefreshing: false,
  })
  globalThis.localStorage.clear()
  globalThis.window.location.href = ''
}

test('single-flight refresh coordinates concurrent 401 retries', async () => {
  resetStore()
  useAuthStore.setState({
    user: createUser(),
    session: createSession(),
    isAuthenticated: true,
    isRefreshing: false,
  })

  const originalFetch = globalThis.fetch
  let refreshCalls = 0

  // Capture the original refreshSession and replace with a mock
  const originalRefreshSession = useAuthStore.getState().refreshSession
  useAuthStore.setState({
    refreshSession: async () => {
      refreshCalls += 1
      useAuthStore.setState((state) => ({
        session: state.session
          ? { ...state.session, access_token: 'new-token', refresh_token: 'new-refresh' }
          : null,
      }))
      return true
    },
  })

  let protected401s = 0

  globalThis.fetch = async (input) => {
    const url = getFetchUrl(input)
    if (url.endsWith('/protected') && protected401s < 2) {
      protected401s += 1
      return new Response(null, { status: 401 })
    }
    return new Response(JSON.stringify({ success: true }), {
      status: 200,
      headers: { 'Content-Type': 'application/json' },
    })
  }

  try {
    await Promise.all([api.request('/protected'), api.request('/protected')])
    assert.equal(refreshCalls, 1)
  } finally {
    globalThis.fetch = originalFetch
    useAuthStore.setState({ refreshSession: originalRefreshSession })
    resetStore()
  }
})

test('retries preserve method, headers, and body', async () => {
  resetStore()
  useAuthStore.setState({
    user: createUser(),
    session: createSession(),
    isAuthenticated: true,
    isRefreshing: false,
  })

  const originalFetch = globalThis.fetch
  const originalRefreshSession = useAuthStore.getState().refreshSession
  useAuthStore.setState({
    refreshSession: async () => {
      useAuthStore.setState((state) => ({
        session: state.session
          ? { ...state.session, access_token: 'new-token', refresh_token: 'new-refresh' }
          : null,
      }))
      return true
    },
  })

  const fetchCalls: Array<{ url: string; init: RequestInit | undefined }> = []
  let answered401 = false

  globalThis.fetch = async (input, init) => {
    const url = getFetchUrl(input)
    fetchCalls.push({ url, init })
    if (url.endsWith('/protected') && !answered401) {
      answered401 = true
      return new Response(null, { status: 401 })
    }
    return new Response(JSON.stringify({ ok: true }), {
      status: 200,
      headers: { 'Content-Type': 'application/json' },
    })
  }

  const body = JSON.stringify({ foo: 'bar' })
  try {
    await api.request('/protected', {
      method: 'POST',
      body,
      headers: {
        'X-Test': 'header-value',
      },
    })

    const calls = fetchCalls.filter((call) => call.url.endsWith('/protected'))
    assert.equal(calls.length, 2)
    assert.equal(calls[0].init?.method, 'POST')
    assert.equal(calls[0].init?.body, body)

    const headerValue = (init: RequestInit | undefined, key: string) => {
      const headers = init?.headers
      if (!headers) return null
      if (headers instanceof Headers) {
        return headers.get(key)
      }
      if (Array.isArray(headers)) {
        return headers.find((entry) => entry[0].toLowerCase() === key.toLowerCase())?.[1] ?? null
      }
      return (headers as Record<string, string>)[key] ?? null
    }

    assert.equal(headerValue(calls[1].init, 'X-Test'), 'header-value')
    assert.equal(headerValue(calls[1].init, 'Authorization'), 'Bearer new-token')
    assert.equal(calls[1].init?.body, body)
  } finally {
    globalThis.fetch = originalFetch
    useAuthStore.setState({ refreshSession: originalRefreshSession })
    resetStore()
  }
})

test('fetchResponse replays unauthorized requests with a refreshed bearer token', async () => {
  resetStore()
  useAuthStore.setState({
    user: createUser(),
    session: createSession(),
    isAuthenticated: true,
    isRefreshing: false,
  })

  const originalFetch = globalThis.fetch
  const originalRefreshSession = useAuthStore.getState().refreshSession
  useAuthStore.setState({
    refreshSession: async () => {
      useAuthStore.setState((state) => ({
        session: state.session
          ? { ...state.session, access_token: 'raw-new-token', refresh_token: 'raw-new-refresh' }
          : null,
      }))
      return true
    },
  })

  const authHeaders: string[] = []
  let answered401 = false

  globalThis.fetch = async (input, init) => {
    const url = getFetchUrl(input)
    const headers = new Headers(init?.headers)
    authHeaders.push(headers.get('Authorization') || '')

    if (url.endsWith('/download') && !answered401) {
      answered401 = true
      return new Response(null, { status: 401 })
    }

    return new Response('binary-payload', {
      status: 200,
      headers: { 'Content-Type': 'application/octet-stream' },
    })
  }

  try {
    const response = await api.fetchResponse('/download', { method: 'GET' })
    const body = await response.text()

    assert.equal(body, 'binary-payload')
    assert.deepEqual(authHeaders, ['Bearer old-token', 'Bearer raw-new-token'])
  } finally {
    globalThis.fetch = originalFetch
    useAuthStore.setState({ refreshSession: originalRefreshSession })
    resetStore()
  }
})
