import { api } from './api'
import type { User, Session, SignupResponse } from '../types'

interface LoginResponse {
  session: Session
  user: User
}

interface ResetPasswordResponse {
  message: string
}

interface UpdatePasswordRequest {
  token: string
  new_password: string
}

interface UpdateProfileRequest {
  full_name?: string
  avatar_url?: string
}

export const authService = {
  async login(email: string, password: string): Promise<LoginResponse> {
    return api.post<LoginResponse>('/auth/login', { email, password })
  },

  async signup(email: string, password: string, fullName: string): Promise<SignupResponse> {
    return api.post<SignupResponse>('/auth/signup', {
      email,
      password,
      full_name: fullName
    })
  },

  async resendConfirmationEmail(email: string): Promise<{ message: string }> {
    return api.post<{ message: string }>('/auth/resend-confirmation', { email })
  },

  async logout(): Promise<void> {
    return api.post('/auth/logout')
  },

  async resetPassword(email: string): Promise<ResetPasswordResponse> {
    return api.post<ResetPasswordResponse>('/auth/forgot-password', { email })
  },

  async updatePassword(token: string, newPassword: string): Promise<ResetPasswordResponse> {
    const payload: UpdatePasswordRequest = {
      token,
      new_password: newPassword,
    }
    return api.post<ResetPasswordResponse>('/auth/reset-password', payload)
  },

  async getProfile(): Promise<User> {
    return api.get<User>('/auth/me')
  },

  async updateProfile(data: UpdateProfileRequest): Promise<User> {
    return api.patch<User>('/auth/me', data)
  },
}
