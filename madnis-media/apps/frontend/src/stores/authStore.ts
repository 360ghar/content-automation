import { create } from 'zustand'
import { persist, devtools } from 'zustand/middleware'
import type { User, Session, SignupResponse } from '@/types'

interface ApiError extends Error {
  code?: string
  details?: Record<string, unknown>
}

interface AuthState {
  user: User | null
  session: Session | null
  isLoading: boolean
  isAuthenticated: boolean
  error: string | null
  pendingVerificationEmail: string | null
  setUser: (user: User | null) => void
  setSession: (session: Session | null) => void
  setLoading: (loading: boolean) => void
  setError: (error: string | null) => void
  setPendingVerificationEmail: (email: string | null) => void
  clearError: () => void
  login: (email: string, password: string) => Promise<void>
  signup: (email: string, password: string, fullName: string) => Promise<boolean>
  logout: () => Promise<void>
  resetPassword: (email: string) => Promise<void>
  resendConfirmation: (email: string) => Promise<void>
  updateProfile: (data: Partial<User>) => Promise<void>
  checkSession: () => Promise<void>
}

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:3000/api'

async function apiRequest<T>(
  endpoint: string,
  options: RequestInit = {}
): Promise<T> {
  const response = await fetch(`${API_BASE}${endpoint}`, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...options.headers,
    },
  })

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({ message: 'Request failed' }))
    const error = new Error(errorData.message || errorData.error || `HTTP ${response.status}`) as ApiError
    error.code = errorData.code
    error.details = errorData.details
    throw error
  }

  return response.json()
}

export const useAuthStore = create<AuthState>()(
  devtools(
    persist(
      (set, get) => ({
        user: null,
        session: null,
        isLoading: false,
        isAuthenticated: false,
        error: null,
        pendingVerificationEmail: null,

        setUser: (user) => set({ user, isAuthenticated: !!user }),
        setSession: (session) => set({ session, isAuthenticated: !!session }),
        setLoading: (isLoading) => set({ isLoading }),
        setError: (error) => set({ error }),
        setPendingVerificationEmail: (email) => set({ pendingVerificationEmail: email }),
        clearError: () => set({ error: null }),

        login: async (email, password) => {
          set({ isLoading: true, error: null })
          try {
            const response = await apiRequest<{
              access_token: string
              refresh_token: string
              expires_in?: number
              session?: Session
              user?: User
            }>('/auth/login', {
              method: 'POST',
              body: JSON.stringify({ email, password }),
            })
            const user =
              response.user ||
              (await apiRequest<User>('/auth/me', {
                headers: {
                  Authorization: `Bearer ${response.access_token}`,
                },
              }))
            const session: Session =
              response.session || {
                access_token: response.access_token,
                refresh_token: response.refresh_token,
                expires_at:
                  Math.floor(Date.now() / 1000) + (response.expires_in || 1800),
                user,
              }
            set({ session, user, isAuthenticated: true, isLoading: false, pendingVerificationEmail: null })
          } catch (error) {
            const apiError = error as ApiError
            set({
              error: apiError.message || 'Login failed',
              isLoading: false,
            })
            throw error
          }
        },

        signup: async (email, password, fullName): Promise<boolean> => {
          set({ isLoading: true, error: null, pendingVerificationEmail: null })
          try {
            const response = await apiRequest<SignupResponse>('/auth/signup', {
              method: 'POST',
              body: JSON.stringify({ email, password, full_name: fullName }),
            })

            // Check if email confirmation is required
            if (response.requires_email_confirmation) {
              set({
                isLoading: false,
                pendingVerificationEmail: response.email || email,
              })
              return true // Indicates email confirmation is pending
            }

            // Auto-login successful
            const user = response.user ||
              (await apiRequest<User>('/auth/me', {
                headers: {
                  Authorization: `Bearer ${response.access_token}`,
                },
              }))
            const session: Session = response.session || {
              access_token: response.access_token!,
              refresh_token: response.refresh_token!,
              expires_at:
                Math.floor(Date.now() / 1000) + (response.expires_in || 1800),
              user: user!,
            }
            set({ session, user: user!, isAuthenticated: true, isLoading: false })
            return false // Indicates immediate login, no confirmation needed
          } catch (error) {
            const apiError = error as ApiError
            set({
              error: apiError.message || 'Signup failed',
              isLoading: false,
            })
            throw error
          }
        },

        logout: async () => {
          set({ isLoading: true })
          const token = get().session?.access_token
          try {
            await apiRequest('/auth/logout', {
              method: 'POST',
              headers: token ? { Authorization: `Bearer ${token}` } : {},
            })
          } catch {
            // Ignore logout errors
          } finally {
            set({
              user: null,
              session: null,
              isAuthenticated: false,
              isLoading: false,
              error: null,
              pendingVerificationEmail: null,
            })
          }
        },

        resetPassword: async (email) => {
          set({ isLoading: true, error: null })
          try {
            await apiRequest<{ message: string }>('/auth/forgot-password', {
              method: 'POST',
              body: JSON.stringify({ email }),
            })
            set({ isLoading: false })
          } catch (error) {
            const apiError = error as ApiError
            set({
              error: apiError.message || 'Reset password failed',
              isLoading: false,
            })
            throw error
          }
        },

        resendConfirmation: async (email) => {
          set({ isLoading: true, error: null })
          try {
            await apiRequest<{ message: string }>('/auth/resend-confirmation', {
              method: 'POST',
              body: JSON.stringify({ email }),
            })
            set({ isLoading: false })
          } catch (error) {
            const apiError = error as ApiError
            set({
              error: apiError.message || 'Failed to resend confirmation email',
              isLoading: false,
            })
            throw error
          }
        },

        updateProfile: async (data) => {
          set({ isLoading: true, error: null })
          try {
            const user = await apiRequest<User>('/auth/me', {
              method: 'PATCH',
              body: JSON.stringify(data),
              headers: {
                Authorization: `Bearer ${get().session?.access_token || ''}`,
              },
            })
            set({ user, isLoading: false })
          } catch (error) {
            const apiError = error as ApiError
            set({
              error: apiError.message || 'Update profile failed',
              isLoading: false,
            })
            throw error
          }
        },

        checkSession: async () => {
          const session = get().session
          if (!session?.access_token) {
            set({ isAuthenticated: false, user: null })
            return
          }

          if (session.expires_at && Date.now() / 1000 > session.expires_at) {
            set({ session: null, user: null, isAuthenticated: false })
            return
          }

          set({ isLoading: true })
          try {
            const user = await apiRequest<User>('/auth/me', {
              headers: {
                Authorization: `Bearer ${session.access_token}`,
              },
            })
            set({ user, isAuthenticated: true, isLoading: false })
          } catch {
            set({
              session: null,
              user: null,
              isAuthenticated: false,
              isLoading: false,
            })
          }
        },
      }),
      {
        name: 'auth-storage',
        partialize: (state) => ({ 
          session: state.session,
          user: state.user,
        }),
      }
    ),
    { name: 'AuthStore' }
  )
)
