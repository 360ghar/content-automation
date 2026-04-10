import { create } from 'zustand'
import { persist, devtools } from 'zustand/middleware'
import type { User, Session } from '../types/index.ts'
import { ApiClientError, api } from '../services/api.ts'
import { authService } from '../services/authService.ts'
import { supabase } from '../lib/supabase.ts'

interface AuthState {
  user: User | null
  session: Session | null
  isLoading: boolean
  isAuthenticated: boolean
  error: string | null
  errorCode: string | null
  pendingVerificationEmail: string | null
  isRefreshing: boolean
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
  refreshSession: () => Promise<boolean>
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
        isRefreshing: false,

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
            const result = await authService.login(email, password)
            // Fetch full profile from backend (auto-creates if missing)
            const user = await api.request<User>('/auth/me', {
              method: 'GET',
              headers: { Authorization: `Bearer ${result.access_token}` },
            })
            const session: Session = {
              access_token: result.access_token,
              refresh_token: result.refresh_token,
              expires_at: result.expires_at,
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
            const result = await authService.signup(email, password, fullName)

            if (result.requires_email_confirmation) {
              set({
                isLoading: false,
                error: null,
                errorCode: null,
                pendingVerificationEmail: result.email,
              })
              return true
            }

            // Auto-login: fetch profile (also creates it if new user)
            const user = await api.request<User>('/auth/me', {
              method: 'GET',
              headers: { Authorization: `Bearer ${result.access_token}` },
            })
            const session: Session = {
              access_token: result.access_token!,
              refresh_token: result.refresh_token!,
              expires_at: result.expires_at!,
              user,
            }
            set({
              session,
              user,
              isAuthenticated: true,
              isLoading: false,
              error: null,
              errorCode: null,
            })
            return false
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
            // Ignore logout errors — user is being logged out regardless
          } finally {
            set({
              user: null,
              session: null,
              isAuthenticated: false,
              isLoading: false,
              error: null,
              errorCode: null,
              pendingVerificationEmail: null,
              isRefreshing: false,
            })
            void Promise.all([
              import('./pipelineStore.ts').then(({ usePipelineStore }) => {
                usePipelineStore.getState().reset()
              }),
              import('./chatStore.ts').then(({ useChatStore }) => {
                useChatStore.getState().clearMessages()
              }),
              import('./projectStore.ts').then(({ useProjectStore }) => {
                useProjectStore.setState({ projects: [], error: null })
              }),
              import('./uiStore.ts').then(({ useUIStore }) => {
                useUIStore.getState().clearToasts()
              }),
            ]).catch(() => {
              // Ignore cleanup failures in test or partial-runtime environments.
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
          const { data: { session } } = await supabase.auth.getSession()
          if (!session) {
            set({ isAuthenticated: false, user: null, session: null })
            return
          }

          set({ isLoading: true })
          try {
            const user = await api.request<User>('/auth/me', {
              method: 'GET',
              headers: { Authorization: `Bearer ${session.access_token}` },
            })
            const storedSession: Session = {
              access_token: session.access_token,
              refresh_token: session.refresh_token,
              expires_at: session.expires_at ?? Math.floor(Date.now() / 1000) + 3600,
              user,
            }
            set({
              user,
              session: storedSession,
              isAuthenticated: true,
              isLoading: false,
              error: null,
              errorCode: null,
            })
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

        refreshSession: async (): Promise<boolean> => {
          set({ isRefreshing: true })
          try {
            const { data, error } = await supabase.auth.refreshSession()
            if (error || !data.session) {
              set({ session: null, user: null, isAuthenticated: false, isRefreshing: false })
              return false
            }
            const currentUser = get().user
            if (!currentUser) {
              set({ session: null, user: null, isAuthenticated: false, isRefreshing: false })
              return false
            }
            const newSession: Session = {
              access_token: data.session.access_token,
              refresh_token: data.session.refresh_token,
              expires_at: data.session.expires_at ?? Math.floor(Date.now() / 1000) + 3600,
              user: currentUser,
            }
            set({ session: newSession, isRefreshing: false })
            return true
          } catch {
            set({ session: null, user: null, isAuthenticated: false, isRefreshing: false })
            return false
          }
        },
      }),
      {
        name: 'auth-storage',
        partialize: (state) => ({
          session: state.session,
          user: state.user,
          pendingVerificationEmail: state.pendingVerificationEmail,
        }),
        onRehydrateStorage: () => (state) => {
          if (state?.session?.access_token) {
            // Defer session validation until after rehydration completes
            // to avoid async state updates racing with Zustand's rehydration.
            queueMicrotask(() => state.checkSession())
          }
        },
      }
    ),
    { name: 'AuthStore' }
  )
)

// Sync Supabase auth state changes into the Zustand store.
// This covers automatic token refreshes and sign-out events from other tabs.
supabase.auth.onAuthStateChange((event, session) => {
  if (event === 'TOKEN_REFRESHED' && session) {
    const currentUser = useAuthStore.getState().user
    if (!currentUser) return
    useAuthStore.setState({
      session: {
        access_token: session.access_token,
        refresh_token: session.refresh_token,
        expires_at: session.expires_at ?? Math.floor(Date.now() / 1000) + 3600,
        user: currentUser,
      },
    })
  } else if (event === 'SIGNED_OUT') {
    useAuthStore.setState({
      session: null,
      user: null,
      isAuthenticated: false,
      isRefreshing: false,
      pendingVerificationEmail: null,
      error: null,
      errorCode: null,
    })
    void Promise.all([
      import('./pipelineStore.ts').then(({ usePipelineStore }) => {
        usePipelineStore.getState().reset()
      }),
      import('./chatStore.ts').then(({ useChatStore }) => {
        useChatStore.getState().clearMessages()
      }),
      import('./projectStore.ts').then(({ useProjectStore }) => {
        useProjectStore.setState({ projects: [], error: null })
      }),
      import('./uiStore.ts').then(({ useUIStore }) => {
        useUIStore.getState().clearToasts()
      }),
    ]).catch(() => {
      // Ignore cleanup failures in test or partial-runtime environments.
    })
  }
})
