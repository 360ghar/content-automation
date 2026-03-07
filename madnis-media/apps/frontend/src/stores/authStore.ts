import { create } from 'zustand'
import { persist, devtools } from 'zustand/middleware'
import type { User, Session } from '@/types'
import { ApiClientError, api } from '@/services/api'
import { authService } from '@/services/authService'

interface AuthState {
  user: User | null
  session: Session | null
  isLoading: boolean
  isAuthenticated: boolean
  error: string | null
  errorCode: string | null
  pendingVerificationEmail: string | null
  setUser: (user: User | null) => void
  setSession: (session: Session | null) => void
  setLoading: (loading: boolean) => void
  setError: (error: string | null) => void
  setErrorCode: (errorCode: string | null) => void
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

function getErrorState(error: unknown, fallbackMessage: string) {
  if (error instanceof ApiClientError) {
    return {
      error: error.message || fallbackMessage,
      errorCode: error.code || null,
    }
  }

  if (error instanceof Error) {
    return {
      error: error.message || fallbackMessage,
      errorCode: null,
    }
  }

  return {
    error: fallbackMessage,
    errorCode: null,
  }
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
        errorCode: null,
        pendingVerificationEmail: null,

        setUser: (user) => set({ user, isAuthenticated: !!user }),
        setSession: (session) => set({ session, isAuthenticated: !!session }),
        setLoading: (isLoading) => set({ isLoading }),
        setError: (error) => set({ error }),
        setErrorCode: (errorCode) => set({ errorCode }),
        setPendingVerificationEmail: (email) => set({ pendingVerificationEmail: email }),
        clearError: () => set({ error: null, errorCode: null }),

        login: async (email, password) => {
          set({ isLoading: true, error: null, errorCode: null })
          try {
            const response = await authService.login(email, password) as {
              access_token: string
              refresh_token: string
              expires_in?: number
              session?: Session
              user?: User
            }
            const user =
              response.user ||
              (await api.request<User>('/auth/me', {
                method: 'GET',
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
            set({
              session,
              user,
              isAuthenticated: true,
              isLoading: false,
              error: null,
              errorCode: null,
              pendingVerificationEmail: null,
            })
          } catch (error) {
            set({ ...getErrorState(error, 'Login failed'), isLoading: false })
            throw error
          }
        },

        signup: async (email, password, fullName): Promise<boolean> => {
          set({ isLoading: true, error: null, errorCode: null, pendingVerificationEmail: null })
          try {
            const response = await authService.signup(email, password, fullName)

            // Check if email confirmation is required
            if (response.requires_email_confirmation) {
              set({
                isLoading: false,
                error: null,
                errorCode: null,
                pendingVerificationEmail: response.email || email,
              })
              return true // Indicates email confirmation is pending
            }

            // Auto-login successful
            const user = response.user ||
              (await api.request<User>('/auth/me', {
                method: 'GET',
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
            set({
              session,
              user: user!,
              isAuthenticated: true,
              isLoading: false,
              error: null,
              errorCode: null,
            })
            return false // Indicates immediate login, no confirmation needed
          } catch (error) {
            set({ ...getErrorState(error, 'Signup failed'), isLoading: false })
            throw error
          }
        },

        logout: async () => {
          set({ isLoading: true })
          try {
            await authService.logout()
          } catch {
            // Ignore logout errors
          } finally {
            set({
              user: null,
              session: null,
              isAuthenticated: false,
              isLoading: false,
              error: null,
              errorCode: null,
              pendingVerificationEmail: null,
            })
          }
        },

        resetPassword: async (email) => {
          set({ isLoading: true, error: null, errorCode: null })
          try {
            await authService.resetPassword(email)
            set({ isLoading: false, error: null, errorCode: null })
          } catch (error) {
            set({ ...getErrorState(error, 'Reset password failed'), isLoading: false })
            throw error
          }
        },

        resendConfirmation: async (email) => {
          set({ isLoading: true, error: null, errorCode: null })
          try {
            await authService.resendConfirmationEmail(email)
            set({ isLoading: false, error: null, errorCode: null })
          } catch (error) {
            set({
              ...getErrorState(error, 'Failed to resend confirmation email'),
              isLoading: false,
            })
            throw error
          }
        },

        updateProfile: async (data) => {
          set({ isLoading: true, error: null, errorCode: null })
          try {
            const user = await authService.updateProfile(data)
            set({ user, isLoading: false, error: null, errorCode: null })
          } catch (error) {
            set({ ...getErrorState(error, 'Update profile failed'), isLoading: false })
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
            const user = await api.request<User>('/auth/me', {
              method: 'GET',
              headers: {
                Authorization: `Bearer ${session.access_token}`,
              },
            })
            set({ user, isAuthenticated: true, isLoading: false, error: null, errorCode: null })
          } catch {
            set({
              session: null,
              user: null,
              isAuthenticated: false,
              isLoading: false,
              error: null,
              errorCode: null,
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
