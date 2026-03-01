import { getStoredAuthToken } from './api'

type EventHandler = (data: unknown) => void

interface WebSocketMessage {
  type: string
  payload: unknown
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

  constructor() {
    const wsUrl = import.meta.env.VITE_WS_URL || 'ws://localhost:3000/ws'
    this.url = wsUrl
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

    const wsUrl = `${this.url}?project=${this.projectId}&token=${encodeURIComponent(token)}`

    this.manualDisconnect = false
    this.connectionGeneration++
    const generation = this.connectionGeneration

    try {
      this.ws = new WebSocket(wsUrl)

      this.ws.onopen = () => {
        if (generation !== this.connectionGeneration) return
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

        if (!event.wasClean && this.reconnectAttempts < this.maxReconnectAttempts) {
          this.reconnectAttempts++
          this.reconnectTimeout = setTimeout(() => {
            if (generation === this.connectionGeneration) {
              this.connectInternal()
            }
          }, this.reconnectDelay * this.reconnectAttempts)
        }
      }

      this.ws.onerror = () => {
        if (generation !== this.connectionGeneration) return
        this.setStatus('error')
      }

      this.ws.onmessage = (event) => {
        if (generation !== this.connectionGeneration) return
        try {
          const parsed = JSON.parse(event.data) as Record<string, unknown>
          const message: WebSocketMessage = {
            type: String(parsed.type || 'unknown'),
            payload:
              parsed.payload !== undefined
                ? parsed.payload
                : Object.fromEntries(
                    Object.entries(parsed).filter(([key]) => key !== 'type' && key !== 'timestamp')
                  ),
            timestamp:
              typeof parsed.timestamp === 'string'
                ? parsed.timestamp
                : new Date().toISOString(),
          }
          this.handleMessage(message)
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

    this.connectionGeneration++
    this.setStatus('disconnected')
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
}

export const websocketService = new WebSocketService()
export type { ConnectionStatus }
