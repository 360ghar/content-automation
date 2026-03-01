import { create } from 'zustand'
import { devtools } from 'zustand/middleware'
import type { Toast } from '../types'

interface UIState {
  sidebarOpen: boolean
  modalOpen: string | null
  toasts: Toast[]
  sidebarCollapsed: boolean
  toggleSidebar: () => void
  setSidebarOpen: (open: boolean) => void
  toggleSidebarCollapsed: () => void
  openModal: (modalId: string) => void
  closeModal: () => void
  addToast: (toast: Omit<Toast, 'id'>) => string
  removeToast: (id: string) => void
  clearToasts: () => void
}

function generateId(): string {
  return `toast_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`
}

export const useUIStore = create<UIState>()(
  devtools(
    (set, get) => ({
      sidebarOpen: true,
      modalOpen: null,
      toasts: [],
      sidebarCollapsed: false,

      toggleSidebar: () => set((state) => ({ sidebarOpen: !state.sidebarOpen })),
      setSidebarOpen: (sidebarOpen) => set({ sidebarOpen }),
      toggleSidebarCollapsed: () => 
        set((state) => ({ sidebarCollapsed: !state.sidebarCollapsed })),

      openModal: (modalId) => set({ modalOpen: modalId }),
      closeModal: () => set({ modalOpen: null }),

      addToast: (toast) => {
        const id = generateId()
        const duration = toast.duration ?? 5000
        
        const newToast: Toast = {
          id,
          type: toast.type,
          title: toast.title,
          message: toast.message,
          duration,
        }

        set((state) => ({
          toasts: [...state.toasts, newToast],
        }))

        if (duration > 0) {
          setTimeout(() => {
            get().removeToast(id)
          }, duration)
        }

        return id
      },

      removeToast: (id) => 
        set((state) => ({
          toasts: state.toasts.filter((t) => t.id !== id),
        })),

      clearToasts: () => set({ toasts: [] }),
    }),
    { name: 'UIStore' }
  )
)

export const toast = {
  success: (title: string, message?: string) => 
    useUIStore.getState().addToast({ type: 'success', title, message }),
  error: (title: string, message?: string) => 
    useUIStore.getState().addToast({ type: 'error', title, message }),
  warning: (title: string, message?: string) => 
    useUIStore.getState().addToast({ type: 'warning', title, message }),
  info: (title: string, message?: string) => 
    useUIStore.getState().addToast({ type: 'info', title, message }),
}
