import { useAuthStore } from '@/stores/authStore'
import { showToast } from '@/components/ui/Toast'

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

interface ApiError {
  message: string
  status: number
  code?: string
  details?: Record<string, unknown>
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

  private async handleResponse<T>(response: Response): Promise<T> {
    let interceptedResponse = response
    for (const interceptor of this.responseInterceptors) {
      interceptedResponse = await interceptor(interceptedResponse)
    }

    if (!interceptedResponse.ok) {
      let errorData: ApiError
      try {
        const data = await interceptedResponse.json()
        errorData = {
          message: data.message || data.error || `HTTP Error ${interceptedResponse.status}`,
          status: interceptedResponse.status,
          code: data.code,
          details: data.details,
        }
      } catch {
        errorData = {
          message: `HTTP Error ${interceptedResponse.status}`,
          status: interceptedResponse.status,
        }
      }
      throw new ApiClientError(errorData.message, errorData.status, errorData.code, errorData.details)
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
  code?: string
  details?: Record<string, unknown>

  constructor(message: string, status: number, code?: string, details?: Record<string, unknown>) {
    super(message)
    this.name = 'ApiClientError'
    this.status = status
    this.code = code
    this.details = details
  }
}

export const api = new ApiClient(API_BASE)

// Handle 401 Unauthorized responses by clearing auth state and redirecting to login
api.addResponseInterceptor((response) => {
  if (response.status === 401) {
    useAuthStore.getState().logout()
    showToast.error('Session Expired', 'Please log in again to continue.')
    window.location.href = '/login'
  }
  return response
})

export { ApiClientError, type ApiError }
