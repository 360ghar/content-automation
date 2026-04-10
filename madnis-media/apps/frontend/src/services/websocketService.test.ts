import './testSetup.ts'
import test from 'node:test'
import assert from 'node:assert/strict'

import { websocketService } from './websocketService.ts'

class MockWebSocket {
  static CONNECTING = 0
  static OPEN = 1
  static CLOSING = 2
  static CLOSED = 3
  static instances: MockWebSocket[] = []

  url: string
  readyState = MockWebSocket.CONNECTING
  sent: string[] = []
  onopen: (() => void) | null = null
  onclose: ((event: { wasClean: boolean }) => void) | null = null
  onerror: (() => void) | null = null
  onmessage: ((event: { data: string }) => void) | null = null

  constructor(url: string) {
    this.url = url
    MockWebSocket.instances.push(this)
  }

  send(data: string) {
    this.sent.push(data)
  }

  close() {
    this.readyState = MockWebSocket.CLOSED
    this.onclose?.({ wasClean: true })
  }

  open() {
    this.readyState = MockWebSocket.OPEN
    this.onopen?.()
  }

  emitMessage(payload: unknown) {
    this.onmessage?.({ data: JSON.stringify(payload) })
  }
}

function setStoredAuthToken(token: string) {
  localStorage.setItem(
    'auth-storage',
    JSON.stringify({
      state: {
        session: {
          access_token: token,
        },
      },
    })
  )
}

test('reconnects with the last seen event cursor and suppresses duplicate replayed events', (t) => {
  const originalWebSocket = globalThis.WebSocket

  Object.defineProperty(globalThis, 'WebSocket', {
    value: MockWebSocket,
    writable: true,
  })

  websocketService.resetForTests()
  localStorage.clear()
  MockWebSocket.instances = []
  setStoredAuthToken('ws-token')

  t.after(() => {
    websocketService.resetForTests()
    localStorage.clear()
    MockWebSocket.instances = []
    Object.defineProperty(globalThis, 'WebSocket', {
      value: originalWebSocket,
      writable: true,
    })
  })

  websocketService.connect('project-1')
  const firstConnection = MockWebSocket.instances[0]
  assert.ok(firstConnection)
  assert.match(firstConnection.url, /\?project=project-1$/)

  const received: Array<{ type: string; payload: unknown; event_id?: number }> = []
  const unsubscribe = websocketService.subscribe('*', (message) => {
    received.push(message as { type: string; payload: unknown; event_id?: number })
  })

  firstConnection.open()
  firstConnection.emitMessage({
    type: 'artifact_upsert',
    event_id: 41,
    payload: { id: 'artifact-41' },
  })

  firstConnection.readyState = MockWebSocket.CLOSED
  websocketService.connect('project-1')

  const secondConnection = MockWebSocket.instances[1]
  assert.ok(secondConnection)
  assert.match(secondConnection.url, /[?&]last_event_id=41(?:&|$)/)

  secondConnection.open()
  secondConnection.emitMessage({
    type: 'artifact_upsert',
    event_id: 41,
    payload: { id: 'artifact-41-duplicate' },
  })
  secondConnection.emitMessage({
    type: 'artifact_upsert',
    event_id: 42,
    payload: { id: 'artifact-42' },
  })

  unsubscribe()

  assert.equal(received.length, 2)
  assert.equal(received[0]?.event_id, 41)
  assert.equal(received[1]?.event_id, 42)
})
