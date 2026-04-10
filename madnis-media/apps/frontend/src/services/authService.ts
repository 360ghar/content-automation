import { supabase } from '../lib/supabase.ts'
import { ApiClientError, api } from './api.ts'
import type { User } from '../types/index.ts'

export interface LoginResult {
  access_token: string
  refresh_token: string
  expires_at: number
  user: User | null
}

export interface SignupResult {
  requires_email_confirmation: boolean
  email: string
  access_token?: string
  refresh_token?: string
  expires_at?: number
}

export const authService = {
  async login(email: string, password: string): Promise<LoginResult> {
    const { data, error } = await supabase.auth.signInWithPassword({ email, password })
    if (error) throw error
    if (!data.session) throw new Error('Login failed: no session returned')
    return {
      access_token: data.session.access_token,
      refresh_token: data.session.refresh_token,
      expires_at: data.session.expires_at ?? Math.floor(Date.now() / 1000) + 3600,
      user: null, // profile fetched separately via GET /auth/me
    }
  },

  async signup(email: string, password: string, fullName: string): Promise<SignupResult> {
    const { data, error } = await supabase.auth.signUp({
      email,
      password,
      options: { data: { full_name: fullName } },
    })
    if (error) throw error

    if (!data.session) {
      // Email confirmation required
      return { requires_email_confirmation: true, email }
    }

    return {
      requires_email_confirmation: false,
      email,
      access_token: data.session.access_token,
      refresh_token: data.session.refresh_token,
      expires_at: data.session.expires_at ?? Math.floor(Date.now() / 1000) + 3600,
    }
  },

  async logout(): Promise<void> {
    let backendError: unknown = null

    try {
      await api.post('/auth/logout')
    } catch (error) {
      if (!(error instanceof ApiClientError && (error.status === 401 || error.status === 403))) {
        backendError = error
      }
    }

    const { error } = await supabase.auth.signOut()
    if (error) throw error
    if (backendError) throw backendError
  },

  async resetPassword(email: string): Promise<void> {
    const redirectTo = typeof window !== 'undefined'
      ? `${window.location.origin}/reset-password`
      : undefined
    const { error } = await supabase.auth.resetPasswordForEmail(email, { redirectTo })
    if (error) throw error
  },

  async updatePassword(newPassword: string): Promise<void> {
    const { error } = await supabase.auth.updateUser({ password: newPassword })
    if (error) throw error
  },

  async resendConfirmationEmail(email: string): Promise<{ message: string }> {
    const { error } = await supabase.auth.resend({ type: 'signup', email })
    if (error) throw error
    return { message: 'If an account exists with this email, a confirmation email has been sent' }
  },

  async getProfile(): Promise<User> {
    return api.get<User>('/auth/me')
  },

  async updateProfile(data: { full_name?: string | null; avatar_url?: string | null }): Promise<User> {
    return api.patch<User>('/auth/me', data)
  },
}
