import { useAuthStore } from '../stores/authStore.ts'
import type { ApiError as ApiErrorContract } from '../types/index.ts'

export const API_BASE = import.meta.env?.VITE_API_URL || 'http://localhost:8000'

type ApiEnvelope<T> = { data: T }

export function getStoredAuthToken(): string | null {
  const sessionToken = useAuthStore.getState().session?.access_token
  if (sessionToken) {
    return sessionToken
  }

  const authStorage = localStorage.getItem('auth-storage')
  if (!authStorage) return null

  try {
    const parsed = JSON.parse(authStorage)
    return parsed.state?.session?.access_token || null
  } catch {
    return null
  }
}

export function withAuthHeaders(headers?: HeadersInit): HeadersInit {
  const token = getStoredAuthToken()
  return {
    ...(headers || {}),
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
  }
}

export function unwrapResponseData<T>(payload: T | ApiEnvelope<T> | unknown): T {
  if (
    payload &&
    typeof payload === 'object' &&
    'data' in (payload as Record<string, unknown>)
  ) {
    return (payload as ApiEnvelope<T>).data
  }
  return payload as T
}

interface RequestConfig extends RequestInit {
  params?: Record<string, string | number | boolean | undefined>
}

type ApiErrorDetails = ApiErrorContract['details']

export interface ApiError extends ApiErrorContract {
  status: number
}

interface ParsedErrorPayload {
  message: string
  code: string
  details?: ApiErrorDetails
  statusCode: number
  requestId?: string
}

interface RequestMetadata {
  url: string
  init: RequestInit
  retried?: boolean
}

const responseMetadataStore = {
  map: new WeakMap<Response, RequestMetadata>(),
}

let refreshPromise: Promise<boolean> | null = null

/**
 * Recursively convert snake_case keys to camelCase.
 * Handles nested objects and arrays. Leaves primitives untouched.
 *
 * NAMING DISCIPLINE (IMPORTANT)
 * ----------------------------
 * The frontend boundary convention is that API responses are delivered to
 * callers **as-is (snake_case)**, matching the backend shape.  The
 * `ApiClient` intentionally does NOT auto-apply this helper to every
 * response because a uniform conversion would silently change every
 * existing consumer's field names and is hard to retrofit onto the
 * TypeScript types.
 *
 * Consumers that want camelCase must call `snakeToCamel` explicitly on the
 * specific fields they consume.  Boundary types (`Project`, `Asset`, etc.)
 * should define their fields using the same casing as the backend response
 * so mismatches fail at compile time.
 */
export function snakeToCamel(obj: unknown): unknown {
  if (Array.isArray(obj)) {
    return obj.map(snakeToCamel)
  }
  if (obj !== null && typeof obj === 'object' && !(obj instanceof Date)) {
    const result: Record<string, unknown> = {}
    for (const [key, value] of Object.entries(obj as Record<string, unknown>)) {
      const camelKey = key.replace(/_([a-z])/g, (_, c: string) => c.toUpperCase())
      result[camelKey] = snakeToCamel(value)
    }
    return result
  }
  return obj
}

/**
 * Navigation callback hook.
 *
 * The ApiClient's response interceptor needs to redirect to /login when the
 * user's session has expired (401 with no refresh path).  Using
 * `window.location.href` causes a full page reload that loses any
 * in-progress SPA state.  Instead, the root app registers a navigation
 * callback via `setNavigationCallback()` during mount, and the interceptor
 * uses it in preference to a hard reload.  If no callback is registered
 * (e.g. in tests or if registration failed), we fall back to
 * `window.location.href` so the legacy behavior is preserved.
 */
let navigationCallback: ((target: string) => void) | null = null

export function setNavigationCallback(fn: ((target: string) => void) | null): void {
  navigationCallback = fn
}

class ApiClient {
  private baseUrl: string
  private interceptors: Array<(config: RequestConfig) => RequestConfig> = []
  private responseInterceptors: Array<(response: Response) => Response | Promise<Response>> = []

  constructor(baseUrl: string) {
    this.baseUrl = baseUrl
  }

  addRequestInterceptor(interceptor: (config: RequestConfig) => RequestConfig) {
    this.interceptors.push(interceptor)
  }

  addResponseInterceptor(interceptor: (response: Response) => Response | Promise<Response>) {
    this.responseInterceptors.push(interceptor)
  }

  private buildUrl(endpoint: string, params?: Record<string, string | number | boolean | undefined>): string {
    const url = new URL(`${this.baseUrl}${endpoint}`)
    if (params) {
      Object.entries(params).forEach(([key, value]) => {
        if (value !== undefined) {
          url.searchParams.append(key, String(value))
        }
      })
    }
    return url.toString()
  }

  private async parseErrorPayload(response: Response): Promise<ParsedErrorPayload> {
    try {
      const data = await response.json()
      return {
        message:
          data.message ||
          data.error ||
          data.detail ||
          `HTTP Error ${response.status}`,
        code: data.code || 'HTTP_ERROR',
        details: data.details,
        statusCode: data.statusCode || response.status,
        requestId: data.requestId,
      }
    } catch {
      return {
        message: `HTTP Error ${response.status}`,
        code: 'HTTP_ERROR',
        statusCode: response.status,
      }
    }
  }

  private async parseResponse<T>(response: Response): Promise<T> {
    if (!response.ok) {
      const errorData = await this.parseErrorPayload(response)
      throw new ApiClientError(
        errorData.message,
        errorData.statusCode,
        errorData.code,
        errorData.details,
        errorData.requestId
      )
    }

    if (response.status === 204) {
      return {} as T
    }

    return response.json()
  }

  private async send(endpoint: string, config: RequestConfig = {}): Promise<Response> {
    let processedConfig = { ...config }
    for (const interceptor of this.interceptors) {
      processedConfig = interceptor(processedConfig)
    }

    const { params, ...restConfig } = processedConfig
    const url = this.buildUrl(endpoint, params)

    const token = getStoredAuthToken()
    const headers = new Headers(restConfig.headers)
    if (!(restConfig.body instanceof FormData) && !headers.has('Content-Type')) {
      headers.set('Content-Type', 'application/json')
    }
    if (token) {
      headers.set('Authorization', `Bearer ${token}`)
    }

    const init: RequestInit = {
      ...restConfig,
      headers,
    }

    const response = await fetch(url, init)
    responseMetadataStore.map.set(response, { url, init, retried: false })

    let interceptedResponse = response
    for (const interceptor of this.responseInterceptors) {
      interceptedResponse = await interceptor(interceptedResponse)
    }

    return interceptedResponse
  }

  async request<T>(endpoint: string, config: RequestConfig = {}): Promise<T> {
    const response = await this.send(endpoint, config)
    return this.parseResponse<T>(response)
  }

  async fetchResponse(endpoint: string, config: RequestConfig = {}): Promise<Response> {
    return this.send(endpoint, config)
  }

  async get<T>(endpoint: string, params?: Record<string, string | number | boolean | undefined>): Promise<T> {
    return this.request<T>(endpoint, { method: 'GET', params })
  }

  async post<T>(endpoint: string, data?: unknown): Promise<T> {
    return this.request<T>(endpoint, {
      method: 'POST',
      body: data ? JSON.stringify(data) : undefined,
    })
  }

  async put<T>(endpoint: string, data?: unknown): Promise<T> {
    return this.request<T>(endpoint, {
      method: 'PUT',
      body: data ? JSON.stringify(data) : undefined,
    })
  }

  async patch<T>(endpoint: string, data?: unknown): Promise<T> {
    return this.request<T>(endpoint, {
      method: 'PATCH',
      body: data ? JSON.stringify(data) : undefined,
    })
  }

  async delete<T>(endpoint: string): Promise<T> {
    return this.request<T>(endpoint, { method: 'DELETE' })
  }
}

class ApiClientError extends Error {
  status: number
  statusCode: number
  code: string
  details?: ApiErrorDetails
  requestId?: string

  constructor(
    message: string,
    status: number,
    code = 'HTTP_ERROR',
    details?: ApiErrorDetails,
    requestId?: string
  ) {
    super(message)
    this.name = 'ApiClientError'
    this.status = status
    this.statusCode = status
    this.code = code
    this.details = details
    this.requestId = requestId
  }
}

export const api = new ApiClient(API_BASE)

function isAuthFlowRequest(url: string): boolean {
  return (
    url.includes('/auth/login') ||
    url.includes('/auth/signup') ||
    url.includes('/auth/forgot-password') ||
    url.includes('/auth/reset-password') ||
    url.includes('/auth/resend-confirmation') ||
    url.includes('/auth/logout') ||
    url.includes('/auth/refresh')
  )
}

function shouldHandleUnauthorizedResponse(response: Response): boolean {
  if (response.status !== 401) {
    return false
  }

  const token = getStoredAuthToken()
  const requestUrl = response.url || responseMetadataStore.map.get(response)?.url
  if (!token || !requestUrl) {
    return false
  }

  return !isAuthFlowRequest(requestUrl)
}

function cloneHeadersWithAuthorization(existing: HeadersInit | undefined, token: string): Headers {
  const headers = new Headers(existing)
  headers.set('Authorization', `Bearer ${token}`)
  return headers
}

function handleExpiredSession(): void {
  useAuthStore.setState({
    user: null,
    session: null,
    isAuthenticated: false,
    isLoading: false,
    error: null,
    errorCode: null,
    pendingVerificationEmail: null,
    isRefreshing: false,
  })
  if (typeof document !== 'undefined') {
    import('../components/ui/Toast.tsx').then(({ showToast }) => {
      showToast.error('Session Expired', 'Please log in again to continue.')
    }).catch(() => {
      // Ignore toast rendering failures in non-browser/test environments.
    })
  }
  // Prefer SPA navigation so in-progress state (form inputs, chat drafts,
  // partial uploads) is preserved across the re-login flow.  Fall back to a
  // hard reload only if no navigation callback has been registered — e.g.
  // when this runs outside the React tree or in tests.
  if (navigationCallback) {
    try {
      navigationCallback('/login')
      return
    } catch {
      // Fall through to hard reload if the callback throws.
    }
  }
  if (typeof window !== 'undefined') {
    window.location.href = '/login'
  }
}

async function ensureFreshSession(): Promise<boolean> {
  if (!refreshPromise) {
    refreshPromise = useAuthStore
      .getState()
      .refreshSession()
      .finally(() => {
        // Keep the promise alive briefly so concurrent callers still
        // deduplicate against the same refresh instead of starting a new one.
        const settled = refreshPromise
        setTimeout(() => {
          if (refreshPromise === settled) {
            refreshPromise = null
          }
        }, 100)
      })
  }
  return refreshPromise
}

async function replayOriginalRequest(
  metadata: RequestMetadata,
  token: string
): Promise<Response | null> {
  const retryInit: RequestInit = {
    ...metadata.init,
    headers: cloneHeadersWithAuthorization(metadata.init.headers, token),
  }
  const retryResponse = await fetch(metadata.url, retryInit)
  responseMetadataStore.map.set(retryResponse, {
    url: metadata.url,
    init: retryInit,
    retried: true,
  })
  return retryResponse
}

api.addResponseInterceptor(async (response) => {
  if (!shouldHandleUnauthorizedResponse(response)) {
    return response
  }

  const metadata = responseMetadataStore.map.get(response)
  if (metadata?.retried) {
    handleExpiredSession()
    return response
  }

  const refreshed = await ensureFreshSession()
  if (!refreshed) {
    handleExpiredSession()
    return response
  }

  const newToken = getStoredAuthToken()
  if (!newToken || !metadata) {
    handleExpiredSession()
    return response
  }

  const replayed = await replayOriginalRequest(metadata, newToken)
  if (!replayed) {
    handleExpiredSession()
    return response
  }

  return replayed
})

export function resetApiStateForTests(): void {
  responseMetadataStore.map = new WeakMap<Response, RequestMetadata>()
  refreshPromise = null
  // Clear the module-level navigation callback so a handler registered by
  // one test does not leak into a subsequent test.  This mirrors how the
  // auth-refresh state is cleared above.
  navigationCallback = null
}

export { ApiClientError }
