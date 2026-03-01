import { api } from './api'
import type {
  Plan,
  Subscription,
  PaymentMethod,
  Invoice,
  UsageStats,
  PaymentMethodType,
} from '@/types'

export interface AddPaymentMethodInput {
  type: PaymentMethodType
  brand?: string
  last_four?: string
  expiry_month?: number
  expiry_year?: number
  billing_name?: string
  billing_email?: string
  stripe_payment_method_id?: string
}

export interface CreateSubscriptionInput {
  plan_id: string
  payment_method_id?: string
}

export interface UpdateSubscriptionInput {
  plan_id?: string
  cancel_at_period_end?: boolean
}

export interface ApiAccess {
  key_based_access_enabled: boolean
  keys_issued: number
  requests_per_minute: number
  max_concurrent_jobs: number
  projects_count: number
  storage_used_bytes: number
  storage_limit_bytes: number
}

function normalizePlan(raw: Record<string, unknown>): Plan {
  return {
    id: String(raw.id || ''),
    name: String(raw.name || ''),
    tier: (raw.tier as Plan['tier']) || 'free',
    description: (raw.description as string | null) ?? null,
    price_monthly: Number(raw.price_monthly) || 0,
    price_yearly: Number(raw.price_yearly) || 0,
    currency: String(raw.currency || 'usd'),
    features: Array.isArray(raw.features) ? raw.features.map(String) : [],
    limits: (raw.limits as Record<string, unknown>) || {},
    is_active: Boolean(raw.is_active ?? true),
    sort_order: Number(raw.sort_order) || 0,
    created_at: String(raw.created_at || new Date().toISOString()),
    updated_at: String(raw.updated_at || new Date().toISOString()),
  }
}

function normalizeSubscription(raw: Record<string, unknown>): Subscription {
  return {
    id: String(raw.id || ''),
    user_id: String(raw.user_id || ''),
    plan_id: String(raw.plan_id || ''),
    plan: raw.plan ? normalizePlan(raw.plan as Record<string, unknown>) : undefined,
    status: (raw.status as Subscription['status']) || 'incomplete',
    current_period_start: (raw.current_period_start as string) ?? null,
    current_period_end: (raw.current_period_end as string) ?? null,
    cancel_at_period_end: Boolean(raw.cancel_at_period_end ?? false),
    canceled_at: (raw.canceled_at as string) ?? null,
    trial_start: (raw.trial_start as string) ?? null,
    trial_end: (raw.trial_end as string) ?? null,
    created_at: String(raw.created_at || new Date().toISOString()),
    updated_at: String(raw.updated_at || new Date().toISOString()),
  }
}

function normalizePaymentMethod(raw: Record<string, unknown>): PaymentMethod {
  return {
    id: String(raw.id || ''),
    user_id: String(raw.user_id || ''),
    type: (raw.type as PaymentMethod['type']) || 'card',
    brand: (raw.brand as string) ?? null,
    last_four: (raw.last_four as string) ?? null,
    expiry_month: (raw.expiry_month as number) ?? null,
    expiry_year: (raw.expiry_year as number) ?? null,
    is_default: Boolean(raw.is_default ?? false),
    billing_name: (raw.billing_name as string) ?? null,
    billing_email: (raw.billing_email as string) ?? null,
    created_at: String(raw.created_at || new Date().toISOString()),
    updated_at: String(raw.updated_at || new Date().toISOString()),
  }
}

function normalizeInvoice(raw: Record<string, unknown>): Invoice {
  return {
    id: String(raw.id || ''),
    user_id: String(raw.user_id || ''),
    subscription_id: (raw.subscription_id as string) ?? null,
    amount: Number(raw.amount) || 0,
    currency: String(raw.currency || 'usd'),
    status: (raw.status as Invoice['status']) || 'pending',
    description: (raw.description as string) ?? null,
    invoice_number: (raw.invoice_number as string) ?? null,
    invoice_date: String(raw.invoice_date || new Date().toISOString()),
    period_start: (raw.period_start as string) ?? null,
    period_end: (raw.period_end as string) ?? null,
    paid_at: (raw.paid_at as string) ?? null,
    pdf_url: (raw.pdf_url as string) ?? null,
    created_at: String(raw.created_at || new Date().toISOString()),
  }
}

export const billingService = {
  // Plans
  async getPlans(): Promise<Plan[]> {
    const payload = await api.get<Record<string, unknown>[]>('/billing/plans')
    return payload.map(normalizePlan)
  },

  async getPlanByTier(tier: string): Promise<Plan> {
    const payload = await api.get<Record<string, unknown>>(`/billing/plans/${tier}`)
    return normalizePlan(payload)
  },

  // Subscriptions
  async getSubscription(): Promise<Subscription | null> {
    const payload = await api.get<Record<string, unknown> | null>('/billing/subscription')
    if (!payload) return null
    return normalizeSubscription(payload)
  },

  async createSubscription(data: CreateSubscriptionInput): Promise<Subscription> {
    const payload = await api.post<Record<string, unknown>>('/billing/subscription', data)
    return normalizeSubscription(payload)
  },

  async updateSubscription(data: UpdateSubscriptionInput): Promise<Subscription> {
    const payload = await api.patch<Record<string, unknown>>('/billing/subscription', data)
    return normalizeSubscription(payload)
  },

  async cancelSubscription(): Promise<void> {
    await api.delete('/billing/subscription')
  },

  // Payment Methods
  async getPaymentMethods(): Promise<PaymentMethod[]> {
    const payload = await api.get<Record<string, unknown>[]>('/billing/payment-methods')
    return payload.map(normalizePaymentMethod)
  },

  async addPaymentMethod(data: AddPaymentMethodInput): Promise<PaymentMethod> {
    const payload = await api.post<Record<string, unknown>>('/billing/payment-methods', data)
    return normalizePaymentMethod(payload)
  },

  async deletePaymentMethod(id: string): Promise<void> {
    await api.delete(`/billing/payment-methods/${id}`)
  },

  async setDefaultPaymentMethod(id: string): Promise<PaymentMethod> {
    const payload = await api.patch<Record<string, unknown>>(
      `/billing/payment-methods/${id}/default`,
      {}
    )
    return normalizePaymentMethod(payload)
  },

  // Invoices
  async getInvoices(
    page: number = 1,
    pageSize: number = 20
  ): Promise<{ invoices: Invoice[]; total: number; pages: number }> {
    const payload = await api.get<{
      items: Record<string, unknown>[]
      total: number
      page: number
      page_size: number
      pages: number
    }>('/billing/invoices', { page, page_size: pageSize })

    return {
      invoices: payload.items.map(normalizeInvoice),
      total: payload.total,
      pages: payload.pages,
    }
  },

  async getRecentInvoices(limit: number = 10): Promise<Invoice[]> {
    const payload = await api.get<Record<string, unknown>[]>('/billing/invoices/recent', {
      limit,
    })
    return payload.map(normalizeInvoice)
  },

  // Usage Stats
  async getUsageStats(): Promise<UsageStats> {
    const payload = await api.get<UsageStats>('/billing/usage')
    return {
      projects_count: payload.projects_count || 0,
      storage_used_bytes: payload.storage_used_bytes || 0,
      storage_limit_bytes: payload.storage_limit_bytes || 0,
      monthly_spend: payload.monthly_spend || 0,
    }
  },

  async getApiAccess(): Promise<ApiAccess> {
    const payload = await api.get<ApiAccess>('/billing/api-access')
    return {
      key_based_access_enabled: Boolean(payload.key_based_access_enabled),
      keys_issued: Number(payload.keys_issued) || 0,
      requests_per_minute: Number(payload.requests_per_minute) || 0,
      max_concurrent_jobs: Number(payload.max_concurrent_jobs) || 0,
      projects_count: Number(payload.projects_count) || 0,
      storage_used_bytes: Number(payload.storage_used_bytes) || 0,
      storage_limit_bytes: Number(payload.storage_limit_bytes) || 0,
    }
  },
}
