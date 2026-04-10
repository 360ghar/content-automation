import React from 'react'
import toast, { Toaster as HotToaster } from 'react-hot-toast'
import { cn } from '../../lib/utils'

export interface ToastOptions {
  duration?: number
  position?: 'top-left' | 'top-center' | 'top-right' | 'bottom-left' | 'bottom-center' | 'bottom-right'
}

const ToastContent: React.FC<{
  variant: 'success' | 'error' | 'warning' | 'info'
  title: string
  message?: string
  action?: { label: string; onClick: () => void }
  toastId?: string
}> = ({ variant, title, message, action, toastId }) => {
  const icons = {
    success: (
      <svg className="h-5 w-5 text-success-500" fill="none" viewBox="0 0 24 24" stroke="currentColor">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
      </svg>
    ),
    error: (
      <svg className="h-5 w-5 text-error-500" fill="none" viewBox="0 0 24 24" stroke="currentColor">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
      </svg>
    ),
    warning: (
      <svg className="h-5 w-5 text-warning-500" fill="none" viewBox="0 0 24 24" stroke="currentColor">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
      </svg>
    ),
    info: (
      <svg className="h-5 w-5 text-primary-500" fill="none" viewBox="0 0 24 24" stroke="currentColor">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
      </svg>
    ),
  }

  const borders = {
    success: 'border-l-success-500',
    error: 'border-l-error-500',
    warning: 'border-l-warning-500',
    info: 'border-l-primary-500',
  }

  return (
    <div
      className={cn(
        'flex items-start gap-3 p-4 bg-white dark:bg-surface-900 rounded-xl shadow-soft-lg border border-surface-200 dark:border-surface-800 border-l-4',
        borders[variant]
      )}
    >
      <div className="shrink-0 mt-0.5">{icons[variant]}</div>
      <div className="flex-1">
        <p className="font-medium text-surface-900 dark:text-surface-100">{title}</p>
        {message && <p className="text-sm text-surface-500 dark:text-surface-400 mt-0.5">{message}</p>}
        {action && (
          <button
            onClick={action.onClick}
            className="mt-1 text-sm font-medium text-primary-600 hover:text-primary-700 dark:text-primary-400 dark:hover:text-primary-300 transition-colors"
          >
            {action.label}
          </button>
        )}
      </div>
      <button
        onClick={() => toast.dismiss(toastId)}
        className="shrink-0 text-surface-400 hover:text-surface-600 dark:hover:text-surface-300 transition-colors"
      >
        <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
        </svg>
      </button>
    </div>
  )
}

/**
 * Shows a toast with an "Undo" button. Calls `onConfirm` after `delay` ms
 * unless the user clicks Undo. Returns the toast ID.
 */
export function showUndoableToast(
  title: string,
  message: string,
  onConfirm: () => void,
  delay = 5000,
): string {
  let cancelled = false
  const timer = setTimeout(() => {
    if (!cancelled) onConfirm()
  }, delay)

  const toastId = toast.custom(
    (t) => {
      // When the toast becomes invisible (auto-closed by the library), cancel
      // the pending onConfirm callback so it doesn't fire after unmount.
      if (!t.visible && !cancelled) {
        cancelled = true
        clearTimeout(timer)
      }

      return (
        <div
          className={cn(
            'transform transition-all duration-300 ease-out',
            t.visible ? 'translate-y-0 opacity-100' : 'translate-y-2 opacity-0'
          )}
        >
          <ToastContent
            variant="warning"
            title={title}
            message={message}
            toastId={t.id}
            action={{
              label: 'Undo',
              onClick: () => {
                cancelled = true
                clearTimeout(timer)
                toast.dismiss(t.id)
              },
            }}
          />
        </div>
      )
    },
    { duration: delay + 500, position: 'top-right' }
  )

  return toastId
}

export const showToast = {
  success: (title: string, message?: string, options?: ToastOptions) =>
    toast.custom(
      (t) => (
        <div
          className={cn(
            'transform transition-all duration-300 ease-out',
            t.visible ? 'translate-y-0 opacity-100' : 'translate-y-2 opacity-0'
          )}
        >
          <ToastContent variant="success" title={title} message={message} toastId={t.id} />
        </div>
      ),
      { duration: options?.duration || 4000, position: options?.position || 'top-right' }
    ),
  error: (title: string, message?: string, options?: ToastOptions) =>
    toast.custom(
      (t) => (
        <div
          className={cn(
            'transform transition-all duration-300 ease-out',
            t.visible ? 'translate-y-0 opacity-100' : 'translate-y-2 opacity-0'
          )}
        >
          <ToastContent variant="error" title={title} message={message} toastId={t.id} />
        </div>
      ),
      { duration: options?.duration || 5000, position: options?.position || 'top-right' }
    ),
  warning: (title: string, message?: string, options?: ToastOptions) =>
    toast.custom(
      (t) => (
        <div
          className={cn(
            'transform transition-all duration-300 ease-out',
            t.visible ? 'translate-y-0 opacity-100' : 'translate-y-2 opacity-0'
          )}
        >
          <ToastContent variant="warning" title={title} message={message} toastId={t.id} />
        </div>
      ),
      { duration: options?.duration || 4000, position: options?.position || 'top-right' }
    ),
  info: (title: string, message?: string, options?: ToastOptions) =>
    toast.custom(
      (t) => (
        <div
          className={cn(
            'transform transition-all duration-300 ease-out',
            t.visible ? 'translate-y-0 opacity-100' : 'translate-y-2 opacity-0'
          )}
        >
          <ToastContent variant="info" title={title} message={message} toastId={t.id} />
        </div>
      ),
      { duration: options?.duration || 4000, position: options?.position || 'top-right' }
    ),
}

export const Toaster: React.FC = () => {
  return <HotToaster position="top-right" gutter={8} containerStyle={{ top: 16, right: 16 }} />
}

export { toast, Toaster as Toast }
