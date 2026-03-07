import { useAuthStore } from '../stores/authStore'
import type { User, Session } from '../types'

interface UseAuthReturn {
  user: User | null
  session: Session | null
  isLoading: boolean
  isAuthenticated: boolean
  error: string | null
  errorCode: string | null
  login: (email: string, password: string) => Promise<void>
  signup: (email: string, password: string, fullName: string) => Promise<boolean>
  logout: () => Promise<void>
  resetPassword: (email: string) => Promise<void>
  updateProfile: (data: Partial<User>) => Promise<void>
  checkSession: () => Promise<void>
}

const useAuth = (): UseAuthReturn => {
  const {
    user,
    session,
    isLoading,
    isAuthenticated,
    error,
    errorCode,
    login,
    signup,
    logout,
    resetPassword,
    updateProfile,
    checkSession,
  } = useAuthStore()

  return {
    user,
    session,
    isLoading,
    isAuthenticated,
    error,
    errorCode,
    login,
    signup,
    logout,
    resetPassword,
    updateProfile,
    checkSession,
  }
}

export { useAuth }
