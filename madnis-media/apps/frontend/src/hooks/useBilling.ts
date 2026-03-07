import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { billingService, type CreateSubscriptionInput, type UpdateSubscriptionInput, type AddPaymentMethodInput } from '@/services/billingService'

// Query keys
export const billingKeys = {
  all: ['billing'] as const,
  usage: () => [...billingKeys.all, 'usage'] as const,
  subscription: () => [...billingKeys.all, 'subscription'] as const,
  plans: () => [...billingKeys.all, 'plans'] as const,
  paymentMethods: () => [...billingKeys.all, 'paymentMethods'] as const,
  invoices: () => [...billingKeys.all, 'invoices'] as const,
}

// Hook for fetching usage stats
export function useUsageStats() {
  return useQuery({
    queryKey: billingKeys.usage(),
    queryFn: () => billingService.getUsageStats(),
    staleTime: 60 * 1000, // 1 minute - usage changes frequently
    refetchOnWindowFocus: true,
  })
}

// Hook for fetching subscription
export function useSubscription() {
  return useQuery({
    queryKey: billingKeys.subscription(),
    queryFn: () => billingService.getSubscription(),
    staleTime: 5 * 60 * 1000, // 5 minutes
    refetchOnWindowFocus: false,
  })
}

// Hook for fetching billing plans
export function usePlans() {
  return useQuery({
    queryKey: billingKeys.plans(),
    queryFn: () => billingService.getPlans(),
    staleTime: 30 * 60 * 1000, // 30 minutes - plans rarely change
    refetchOnWindowFocus: false,
  })
}

// Hook for fetching payment methods
export function usePaymentMethods() {
  return useQuery({
    queryKey: billingKeys.paymentMethods(),
    queryFn: () => billingService.getPaymentMethods(),
    staleTime: 5 * 60 * 1000, // 5 minutes
    refetchOnWindowFocus: false,
  })
}

// Hook for fetching recent invoices
export function useRecentInvoices(limit: number = 10) {
  return useQuery({
    queryKey: [...billingKeys.invoices(), 'recent', limit],
    queryFn: () => billingService.getRecentInvoices(limit),
    staleTime: 5 * 60 * 1000, // 5 minutes
    refetchOnWindowFocus: false,
  })
}

// Hook for creating a subscription
export function useCreateSubscription() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (data: CreateSubscriptionInput) => billingService.createSubscription(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: billingKeys.subscription() })
    },
  })
}

// Hook for updating a subscription
export function useUpdateSubscription() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (data: UpdateSubscriptionInput) => billingService.updateSubscription(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: billingKeys.subscription() })
    },
  })
}

// Hook for canceling a subscription
export function useCancelSubscription() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: () => billingService.cancelSubscription(),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: billingKeys.subscription() })
    },
  })
}

// Hook for adding a payment method
export function useAddPaymentMethod() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (data: AddPaymentMethodInput) => billingService.addPaymentMethod(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: billingKeys.paymentMethods() })
    },
  })
}

// Hook for deleting a payment method
export function useDeletePaymentMethod() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (id: string) => billingService.deletePaymentMethod(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: billingKeys.paymentMethods() })
    },
  })
}

// Hook for setting default payment method
export function useSetDefaultPaymentMethod() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (id: string) => billingService.setDefaultPaymentMethod(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: billingKeys.paymentMethods() })
    },
  })
}
