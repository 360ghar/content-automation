import { getStoredAuthToken } from './api.ts'

interface ValidatedWebSocketMessage {
  type: string
  payload: Record<string, unknown>
  event_id?: number
  project_id?: string
  timestamp?: string
}

function validateWebSocketMessage(raw: unknown): ValidatedWebSocketMessage | null {
  if (typeof raw !== 'object' || raw === null) return null
  const msg = raw as Record<string, unknown>
  if (typeof msg.type !== 'string' || !msg.type) return null
  const payload = (typeof msg.payload === 'object' && msg.payload !== null)
    ? msg.payload as Record<string, unknown>
    : {}
  return {
    type: msg.type,
    payload,
    event_id:
      typeof msg.event_id === 'number'
        ? msg.event_id
        : typeof msg.event_id === 'string' && msg.event_id.trim() !== ''
          ? Number(msg.event_id)
          : undefined,
    project_id: typeof msg.project_id === 'string' ? msg.project_id : undefined,
    timestamp: typeof msg.timestamp === 'string' ? msg.timestamp : undefined,
  }
}

type EventHandler = (data: unknown) => void

interface WebSocketMessage {
  type: string
  payload: unknown
  event_id?: number
  timestamp: string
}

type ConnectionStatus = 'connecting' | 'connected' | 'disconnected' | 'error'

class WebSocketService {
  private ws: WebSocket | null = null
  private url: string
  private projectId: string | null = null
  private subscriptions: Map<string, Set<EventHandler>> = new Map()
  private reconnectAttempts = 0
  private maxReconnectAttempts = 5
  private reconnectDelay = 3000
  private reconnectTimeout: ReturnType<typeof setTimeout> | null = null
  private status: ConnectionStatus = 'disconnected'
  private statusListeners: Set<(status: ConnectionStatus) => void> = new Set()
  private heartbeatInterval: ReturnType<typeof setInterval> | null = null
  private manualDisconnect = false
  private connectionGeneration = 0
  private lastEventIdByProject: Map<string, number> = new Map()
  private seenEventIdsByProject: Map<string, { set: Set<number>; order: number[] }> = new Map()
  private maxTrackedEventIds = 200

  constructor() {
    // Prefer explicit VITE_WS_URL.  Otherwise derive from VITE_API_URL so
    // that dev configs which only set the API URL still get a working WS URL.
    // Fall back to the backend's canonical dev port (8000), NOT the
    // frontend's own dev port (3000) which has no /ws endpoint.
    //
    // Either way we normalize the final URL to end in ``/ws``.  Some
    // deployed .env files historically set VITE_WS_URL=ws://host:port
    // without a path, which points at the WebSocket server root instead of
    // the backend's /ws route.  Appending /ws when missing preserves
    // configurations that already include a path.
    const withWsPath = (raw: string): string => {
      const trimmed = raw.replace(/\/+$/, '')
      return /\/ws$/i.test(trimmed) ? trimmed : `${trimmed}/ws`
    }
    const explicit = import.meta.env?.VITE_WS_URL?.trim()
    if (explicit) {
      this.url = withWsPath(explicit)
    } else {
      const apiUrl = import.meta.env?.VITE_API_URL || 'http://localhost:8000'
      const wsBase = apiUrl.replace(/^http/, 'ws')
      this.url = withWsPath(wsBase)
    }
  }

  private getAuthToken(): string | null {
    return getStoredAuthToken()
  }

  private setStatus(status: ConnectionStatus) {
    this.status = status
    this.statusListeners.forEach(listener => listener(status))
  }

  private connectInternal(): void {
    if (!this.projectId) return

    this.setStatus('connecting')
    const token = this.getAuthToken()
    if (!token) {
      this.setStatus('error')
      return
    }

    const wsUrl = new URL(this.url)
    wsUrl.searchParams.set('project', this.projectId)
    const lastEventId = this.lastEventIdByProject.get(this.projectId)
    if (lastEventId !== undefined) {
      wsUrl.searchParams.set('last_event_id', String(lastEventId))
    }

    this.manualDisconnect = false
    this.connectionGeneration++
    const generation = this.connectionGeneration

    try {
      this.ws = new WebSocket(wsUrl.toString())

      this.ws.onopen = () => {
        if (generation !== this.connectionGeneration) return
        // Send auth token as first message frame instead of URL parameter
        if (this.ws?.readyState === WebSocket.OPEN) {
          this.ws.send(JSON.stringify({ type: 'auth', token }))
        }
        this.setStatus('connected')
        this.reconnectAttempts = 0
        this.startHeartbeat()
      }

      this.ws.onclose = (event) => {
        if (generation !== this.connectionGeneration) return
        this.setStatus('disconnected')
        this.stopHeartbeat()

        if (this.manualDisconnect) {
          return
        }

        if (!event.wasClean) {
          if (this.reconnectAttempts >= this.maxReconnectAttempts) {
            this.setStatus('error')
            return  // stop trying
          }
          this.reconnectAttempts++
          const delay = Math.min(
            this.reconnectDelay * Math.pow(2, this.reconnectAttempts - 1) + Math.random() * 1000,
            30000  // max 30 seconds
          )
          this.reconnectTimeout = setTimeout(() => {
            if (generation === this.connectionGeneration) {
              this.connectInternal()
            }
          }, delay)
        }
      }

      this.ws.onerror = () => {
        if (generation !== this.connectionGeneration) return
        this.setStatus('error')
      }

      this.ws.onmessage = (event) => {
        if (generation !== this.connectionGeneration) return
        try {
          const raw = JSON.parse(event.data)
          const message = validateWebSocketMessage(raw)
          if (!message) {
            console.warn('[WS] Invalid message received, skipping:', raw)
            return
          }
          this.handleMessage({
            type: message.type,
            payload: message.payload,
            event_id: message.event_id,
            timestamp: message.timestamp || new Date().toISOString(),
          })
        } catch {
          // ignore parse errors
        }
      }
    } catch {
      this.setStatus('error')
    }
  }

  private startHeartbeat(): void {
    this.stopHeartbeat()
    this.heartbeatInterval = setInterval(() => {
      if (this.ws?.readyState === WebSocket.OPEN) {
        this.ws.send(JSON.stringify({ type: 'ping' }))
      }
    }, 30000)
  }

  private stopHeartbeat(): void {
    if (this.heartbeatInterval) {
      clearInterval(this.heartbeatInterval)
      this.heartbeatInterval = null
    }
  }

  private handleMessage(message: WebSocketMessage): void {
    if (this.projectId && typeof message.event_id === 'number' && Number.isFinite(message.event_id)) {
      let seen = this.seenEventIdsByProject.get(this.projectId)
      if (!seen) {
        seen = { set: new Set(), order: [] }
        this.seenEventIdsByProject.set(this.projectId, seen)
      }
      if (seen.set.has(message.event_id)) {
        return
      }

      seen.set.add(message.event_id)
      seen.order.push(message.event_id)
      if (seen.order.length > this.maxTrackedEventIds) {
        const evicted = seen.order.splice(0, seen.order.length - this.maxTrackedEventIds)
        for (const id of evicted) {
          seen.set.delete(id)
        }
      }
      this.lastEventIdByProject.set(
        this.projectId,
        Math.max(this.lastEventIdByProject.get(this.projectId) || 0, message.event_id)
      )
    }

    const handlers = this.subscriptions.get(message.type)
    if (handlers) {
      handlers.forEach(handler => handler(message.payload))
    }

    const allHandlers = this.subscriptions.get('*')
    if (allHandlers) {
      allHandlers.forEach(handler => handler(message))
    }
  }

  connect(projectId: string): void {
    const sameProject = this.projectId === projectId
    const state = this.ws?.readyState

    if (sameProject && (state === WebSocket.OPEN || state === WebSocket.CONNECTING)) {
      return
    }

    if (!sameProject) {
      this.disconnect()
      this.projectId = projectId
      this.lastEventIdByProject.delete(projectId)
      this.seenEventIdsByProject.delete(projectId)
    } else {
      this.projectId = projectId
    }

    this.connectInternal()
  }

  disconnect(): void {
    if (this.reconnectTimeout) {
      clearTimeout(this.reconnectTimeout)
      this.reconnectTimeout = null
    }

    this.stopHeartbeat()

    if (this.ws) {
      this.manualDisconnect = true
      this.ws.close()
      this.ws = null
    }

    this.reconnectAttempts = 0
    this.connectionGeneration++
    if (this.projectId) {
      this.lastEventIdByProject.delete(this.projectId)
      this.seenEventIdsByProject.delete(this.projectId)
    }
    this.projectId = null
    this.removeAllHandlers()
    this.setStatus('disconnected')
  }

  removeAllHandlers(): void {
    this.subscriptions.clear()
  }

  subscribe(eventType: string, callback: EventHandler): () => void {
    if (!this.subscriptions.has(eventType)) {
      this.subscriptions.set(eventType, new Set())
    }
    this.subscriptions.get(eventType)!.add(callback)

    return () => {
      this.subscriptions.get(eventType)?.delete(callback)
      if (this.subscriptions.get(eventType)?.size === 0) {
        this.subscriptions.delete(eventType)
      }
    }
  }

  unsubscribe(eventType: string, callback?: EventHandler): void {
    if (callback) {
      this.subscriptions.get(eventType)?.delete(callback)
      if (this.subscriptions.get(eventType)?.size === 0) {
        this.subscriptions.delete(eventType)
      }
    } else {
      this.subscriptions.delete(eventType)
    }
  }

  send(event: { type: string; payload?: unknown }): void {
    if (this.ws?.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(event))
    }
  }

  getStatus(): ConnectionStatus {
    return this.status
  }

  onStatusChange(callback: (status: ConnectionStatus) => void): () => void {
    this.statusListeners.add(callback)
    callback(this.status)

    return () => {
      this.statusListeners.delete(callback)
    }
  }

  waitForConnection(timeoutMs = 5000): Promise<void> {
    return new Promise<void>((resolve, reject) => {
      if (this.status === 'connected') {
        resolve()
        return
      }

      let settled = false
      const timeout = setTimeout(() => {
        if (settled) return
        settled = true
        unsubscribe()
        reject(new Error('WebSocket connection timeout'))
      }, timeoutMs)

      const unsubscribe = this.onStatusChange((status) => {
        if (settled) return
        if (status === 'connected') {
          settled = true
          clearTimeout(timeout)
          unsubscribe()
          resolve()
        } else if (status === 'error') {
          settled = true
          clearTimeout(timeout)
          unsubscribe()
          reject(new Error('WebSocket connection failed'))
        }
      })
    })
  }

  resetForTests(): void {
    this.disconnect()
    this.lastEventIdByProject.clear()
    this.seenEventIdsByProject.clear()
    this.statusListeners.clear()
  }
}

export const websocketService = new WebSocketService()
export type { ConnectionStatus }
