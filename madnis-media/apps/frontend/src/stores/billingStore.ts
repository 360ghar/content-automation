import { create } from 'zustand'
import { devtools } from 'zustand/middleware'
import { removeById, upsertById } from '@/lib/listState'
import type {
  Plan,
  Subscription,
  PaymentMethod,
  Invoice,
  UsageStats,
  PaymentMethodType,
} from '@/types'
import { billingService, type CreateSubscriptionInput, type UpdateSubscriptionInput } from '@/services/billingService'

interface BillingState {
  // Data
  subscription: Subscription | null
  plans: Plan[]
  paymentMethods: PaymentMethod[]
  invoices: Invoice[]
  usageStats: UsageStats | null

  // Loading states
  isLoadingSubscription: boolean
  isLoadingPlans: boolean
  isLoadingPaymentMethods: boolean
  isLoadingInvoices: boolean
  isLoadingUsage: boolean
  isCreatingPaymentMethod: boolean
  isUpdatingSubscription: boolean

  // Errors
  error: string | null

  // Actions - Data fetching
  fetchSubscription: () => Promise<void>
  fetchPlans: () => Promise<void>
  fetchPaymentMethods: () => Promise<void>
  fetchInvoices: (page?: number, pageSize?: number) => Promise<void>
  fetchRecentInvoices: (limit?: number) => Promise<void>
  fetchUsageStats: () => Promise<void>
  fetchAllBillingData: () => Promise<void>

  // Actions - Mutations
  createSubscription: (data: CreateSubscriptionInput) => Promise<void>
  updateSubscription: (data: UpdateSubscriptionInput) => Promise<void>
  cancelSubscription: () => Promise<void>
  addPaymentMethod: (data: {
    type: PaymentMethodType
    brand?: string
    last_four?: string
    expiry_month?: number
    expiry_year?: number
    billing_name?: string
  }) => Promise<void>
  deletePaymentMethod: (id: string) => Promise<void>
  setDefaultPaymentMethod: (id: string) => Promise<void>

  // Actions - State management
  clearError: () => void
  resetBillingState: () => void
}

const initialState = {
  subscription: null,
  plans: [],
  paymentMethods: [],
  invoices: [],
  usageStats: null,
  isLoadingSubscription: false,
  isLoadingPlans: false,
  isLoadingPaymentMethods: false,
  isLoadingInvoices: false,
  isLoadingUsage: false,
  isCreatingPaymentMethod: false,
  isUpdatingSubscription: false,
  error: null,
}

export const useBillingStore = create<BillingState>()(
  devtools(
    (set, get) => ({
      ...initialState,

      // Data fetching actions
      fetchSubscription: async () => {
        set({ isLoadingSubscription: true, error: null })
        try {
          const subscription = await billingService.getSubscription()
          set({ subscription, isLoadingSubscription: false })
        } catch (error) {
          set({
            error: error instanceof Error ? error.message : 'Failed to fetch subscription',
            isLoadingSubscription: false,
          })
        }
      },

      fetchPlans: async () => {
        set({ isLoadingPlans: true, error: null })
        try {
          const plans = await billingService.getPlans()
          set({ plans, isLoadingPlans: false })
        } catch (error) {
          set({
            error: error instanceof Error ? error.message : 'Failed to fetch plans',
            isLoadingPlans: false,
          })
        }
      },

      fetchPaymentMethods: async () => {
        set({ isLoadingPaymentMethods: true, error: null })
        try {
          const paymentMethods = await billingService.getPaymentMethods()
          set({ paymentMethods, isLoadingPaymentMethods: false })
        } catch (error) {
          set({
            error: error instanceof Error ? error.message : 'Failed to fetch payment methods',
            isLoadingPaymentMethods: false,
          })
        }
      },

      fetchInvoices: async (page = 1, pageSize = 20) => {
        set({ isLoadingInvoices: true, error: null })
        try {
          const { invoices } = await billingService.getInvoices(page, pageSize)
          set({ invoices, isLoadingInvoices: false })
        } catch (error) {
          set({
            error: error instanceof Error ? error.message : 'Failed to fetch invoices',
            isLoadingInvoices: false,
          })
        }
      },

      fetchRecentInvoices: async (limit = 10) => {
        set({ isLoadingInvoices: true, error: null })
        try {
          const invoices = await billingService.getRecentInvoices(limit)
          set({ invoices, isLoadingInvoices: false })
        } catch (error) {
          set({
            error: error instanceof Error ? error.message : 'Failed to fetch invoices',
            isLoadingInvoices: false,
          })
        }
      },

      fetchUsageStats: async () => {
        set({ isLoadingUsage: true, error: null })
        try {
          const usageStats = await billingService.getUsageStats()
          set({ usageStats, isLoadingUsage: false })
        } catch (error) {
          set({
            error: error instanceof Error ? error.message : 'Failed to fetch usage stats',
            isLoadingUsage: false,
          })
        }
      },

      fetchAllBillingData: async () => {
        const { fetchSubscription, fetchPlans, fetchPaymentMethods, fetchRecentInvoices, fetchUsageStats } = get()
        await Promise.all([
          fetchSubscription(),
          fetchPlans(),
          fetchPaymentMethods(),
          fetchRecentInvoices(),
          fetchUsageStats(),
        ])
      },

      // Mutation actions
      createSubscription: async (data) => {
        set({ isUpdatingSubscription: true, error: null })
        try {
          const subscription = await billingService.createSubscription(data)
          set({ subscription, isUpdatingSubscription: false })
        } catch (error) {
          set({
            error: error instanceof Error ? error.message : 'Failed to create subscription',
            isUpdatingSubscription: false,
          })
          throw error
        }
      },

      updateSubscription: async (data) => {
        set({ isUpdatingSubscription: true, error: null })
        try {
          const subscription = await billingService.updateSubscription(data)
          set({ subscription, isUpdatingSubscription: false })
        } catch (error) {
          set({
            error: error instanceof Error ? error.message : 'Failed to update subscription',
            isUpdatingSubscription: false,
          })
          throw error
        }
      },

      cancelSubscription: async () => {
        set({ isUpdatingSubscription: true, error: null })
        try {
          await billingService.cancelSubscription()
          // Refresh subscription to get updated status
          await get().fetchSubscription()
          set({ isUpdatingSubscription: false })
        } catch (error) {
          set({
            error: error instanceof Error ? error.message : 'Failed to cancel subscription',
            isUpdatingSubscription: false,
          })
          throw error
        }
      },

      addPaymentMethod: async (data) => {
        set({ isCreatingPaymentMethod: true, error: null })
        try {
          const paymentMethod = await billingService.addPaymentMethod(data)
          set((state) => ({
            paymentMethods: paymentMethod.is_default
              ? [
                  paymentMethod,
                  ...state.paymentMethods
                    .filter((pm) => pm.id !== paymentMethod.id)
                    .map((pm) => ({ ...pm, is_default: false })),
                ]
              : upsertById(state.paymentMethods, paymentMethod),
            isCreatingPaymentMethod: false,
          }))
          void get().fetchPaymentMethods().catch(() => undefined)
        } catch (error) {
          set({
            error: error instanceof Error ? error.message : 'Failed to add payment method',
            isCreatingPaymentMethod: false,
          })
          throw error
        }
      },

      deletePaymentMethod: async (id) => {
        set({ error: null })
        try {
          await billingService.deletePaymentMethod(id)
          set((state) => ({
            paymentMethods: removeById(state.paymentMethods, id),
          }))
          void get().fetchPaymentMethods().catch(() => undefined)
        } catch (error) {
          set({
            error: error instanceof Error ? error.message : 'Failed to delete payment method',
          })
          throw error
        }
      },

      setDefaultPaymentMethod: async (id) => {
        set({ error: null })
        try {
          await billingService.setDefaultPaymentMethod(id)
          set((state) => ({
            paymentMethods: state.paymentMethods.map((pm) => ({
              ...pm,
              is_default: pm.id === id,
            })),
          }))
          void get().fetchPaymentMethods().catch(() => undefined)
        } catch (error) {
          set({
            error: error instanceof Error ? error.message : 'Failed to set default payment method',
          })
          throw error
        }
      },

      // State management
      clearError: () => set({ error: null }),
      resetBillingState: () => set(initialState),
    }),
    { name: 'BillingStore' }
  )
)
