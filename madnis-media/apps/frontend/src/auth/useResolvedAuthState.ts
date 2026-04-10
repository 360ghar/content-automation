import { useEffect, useState } from 'react'

import { useAuthStore } from '@/stores/authStore'
import { supabase } from '@/lib/supabase'

import {
  hasSessionToken,
  shouldShowAuthBootstrapLoader,
} from './authRoutingState'

interface ResolvedAuthState {
  isAuthenticated: boolean
  hasSessionToken: boolean
  isChecking: boolean
}

export function useResolvedAuthState(): ResolvedAuthState {
  const { isAuthenticated, session, checkSession, isLoading } = useAuthStore()
  const tokenBackedSession = hasSessionToken(session)
  const [isResolved, setIsResolved] = useState(!tokenBackedSession)

  useEffect(() => {
    let isActive = true

    const resolveSession = async () => {
      if (!tokenBackedSession) {
        // No stored session — check Supabase directly in case it has one
        try {
          const { data: { session: supabaseSession } } = await supabase.auth.getSession()
          if (supabaseSession && isActive) {
            await checkSession()
          }
        } finally {
          if (isActive) setIsResolved(true)
        }
        return
      }

      setIsResolved(false)
      try {
        await checkSession()
      } catch {
        // Session check failed — treat as unresolved auth (not authenticated),
        // but still mark resolved so the UI exits the loading state.
      } finally {
        if (isActive) {
          setIsResolved(true)
        }
      }
    }

    void resolveSession()

    return () => {
      isActive = false
    }
  }, [checkSession, tokenBackedSession, session?.access_token])

  return {
    isAuthenticated,
    hasSessionToken: tokenBackedSession,
    isChecking: shouldShowAuthBootstrapLoader({
      hasToken: tokenBackedSession,
      isLoading,
      isResolved,
    }),
  }
}
