import { useAuthStore } from '@/stores/authStore'
import { showToast } from '@/components/ui/Toast'
import type { ApiError as ApiErrorContract } from '@/types'

export const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:3000/api'

type ApiEnvelope<T> = { data: T }

export function getStoredAuthToken(): string | null {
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

export function unwrapResponseData<T>(payload: T | ApiEnvelope<T>): T {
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

  private async handleResponse<T>(response: Response): Promise<T> {
    let interceptedResponse = response
    for (const interceptor of this.responseInterceptors) {
      interceptedResponse = await interceptor(interceptedResponse)
    }

    if (!interceptedResponse.ok) {
      const errorData = await this.parseErrorPayload(interceptedResponse)
      throw new ApiClientError(
        errorData.message,
        errorData.statusCode,
        errorData.code,
        errorData.details,
        errorData.requestId
      )
    }

    if (interceptedResponse.status === 204) {
      return {} as T
    }

    return interceptedResponse.json()
  }

  async request<T>(endpoint: string, config: RequestConfig = {}): Promise<T> {
    let processedConfig = { ...config }
    for (const interceptor of this.interceptors) {
      processedConfig = interceptor(processedConfig)
    }

    const { params, ...restConfig } = processedConfig
    const url = this.buildUrl(endpoint, params)

    const token = getStoredAuthToken()
    const headers: HeadersInit = {
      'Content-Type': 'application/json',
      ...restConfig.headers,
    }

    if (token) {
      (headers as Record<string, string>)['Authorization'] = `Bearer ${token}`
    }

    const response = await fetch(url, {
      ...restConfig,
      headers,
    })

    return this.handleResponse<T>(response)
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
    url.includes('/auth/logout')
  )
}

function shouldHandleUnauthorizedResponse(response: Response): boolean {
  if (response.status !== 401) {
    return false
  }

  const token = getStoredAuthToken()
  if (!token || !response.url) {
    return false
  }

  return !isAuthFlowRequest(response.url)
}

// Handle authenticated session expiry without hijacking login/signup failures.
api.addResponseInterceptor((response) => {
  if (shouldHandleUnauthorizedResponse(response)) {
    useAuthStore.setState({
      user: null,
      session: null,
      isAuthenticated: false,
      isLoading: false,
      error: null,
      errorCode: null,
      pendingVerificationEmail: null,
    })
    showToast.error('Session Expired', 'Please log in again to continue.')
    window.location.href = '/login'
  }
  return response
})

export { ApiClientError }
