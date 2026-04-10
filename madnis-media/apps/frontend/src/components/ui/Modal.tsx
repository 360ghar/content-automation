import { useEffect, useCallback, useRef } from 'react'
import * as DialogPrimitive from '@radix-ui/react-dialog'
import { cn } from '../../lib/utils'

let openModalCount = 0

export interface ModalProps {
  open: boolean
  onClose: () => void
  children: React.ReactNode
  title?: string
  description?: string
  size?: 'sm' | 'md' | 'lg' | 'xl' | 'full'
  showClose?: boolean
  className?: string
}

const Modal: React.FC<ModalProps> = ({
  open,
  onClose,
  children,
  title,
  description,
  size = 'md',
  showClose = true,
  className,
}) => {
  const sizes = {
    sm: 'max-w-sm',
    md: 'max-w-md',
    lg: 'max-w-lg',
    xl: 'max-w-xl',
    full: 'max-w-4xl',
  }

  const wasOpenRef = useRef(false)

  const handleEscape = useCallback(
    (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        onClose()
      }
    },
    [onClose]
  )

  useEffect(() => {
    if (open) {
      document.addEventListener('keydown', handleEscape)
      openModalCount += 1
      document.body.style.overflow = 'hidden'
      wasOpenRef.current = true
    }
    return () => {
      document.removeEventListener('keydown', handleEscape)
      if (wasOpenRef.current) {
        openModalCount -= 1
        wasOpenRef.current = false
        if (openModalCount <= 0) {
          openModalCount = 0
          document.body.style.overflow = ''
        }
      }
    }
  }, [open, handleEscape])

  return (
    <DialogPrimitive.Root open={open} onOpenChange={(isOpen) => !isOpen && onClose()}>
      <DialogPrimitive.Portal>
        <DialogPrimitive.Overlay
          className={cn(
            'fixed inset-0 z-50 bg-black/50 backdrop-blur-sm',
            'data-[state=open]:animate-fade-in data-[state=closed]:animate-fade-out'
          )}
        />
        <DialogPrimitive.Content
          className={cn(
            'fixed left-1/2 top-1/2 z-50 -translate-x-1/2 -translate-y-1/2',
            'w-[calc(100%-2rem)] rounded-2xl bg-white dark:bg-surface-900',
            'shadow-soft-xl border border-surface-200 dark:border-surface-800',
            'p-6 max-h-[85vh] overflow-y-auto',
            'data-[state=open]:animate-scale-in data-[state=closed]:animate-scale-out',
            sizes[size],
            className
          )}
        >
          {(title || showClose) && (
            <div className="flex items-start justify-between mb-4">
              <div>
                {title && (
                  <DialogPrimitive.Title className="text-xl font-semibold text-surface-900 dark:text-surface-100">
                    {title}
                  </DialogPrimitive.Title>
                )}
                {description && (
                  <DialogPrimitive.Description className="text-sm text-surface-500 dark:text-surface-400 mt-1">
                    {description}
                  </DialogPrimitive.Description>
                )}
              </div>
              {showClose && (
                <DialogPrimitive.Close asChild>
                  <button
                    className={cn(
                      'rounded-lg p-1.5 text-surface-400 hover:text-surface-600',
                      'hover:bg-surface-100 dark:hover:bg-surface-800',
                      'transition-colors duration-200 focus:outline-none focus:ring-2 focus:ring-primary-500/50'
                    )}
                    aria-label="Close"
                  >
                    <svg className="h-5 w-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                    </svg>
                  </button>
                </DialogPrimitive.Close>
              )}
            </div>
          )}
          {children}
        </DialogPrimitive.Content>
      </DialogPrimitive.Portal>
    </DialogPrimitive.Root>
  )
}

const ModalBody: React.FC<{ children: React.ReactNode; className?: string }> = ({
  children,
  className,
}) => <div className={cn('py-2', className)}>{children}</div>

const ModalFooter: React.FC<{ children: React.ReactNode; className?: string }> = ({
  children,
  className,
}) => (
  <div
    className={cn(
      'flex items-center justify-end gap-3 mt-6 pt-4 border-t border-surface-200 dark:border-surface-800',
      className
    )}
  >
    {children}
  </div>
)

export { Modal, ModalBody, ModalFooter }
