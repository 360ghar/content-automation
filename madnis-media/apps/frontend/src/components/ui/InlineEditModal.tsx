import { useState, useCallback, useEffect, useRef } from 'react'
import { Modal, ModalBody, ModalFooter } from './Modal'
import { Button } from './Button'
import { Textarea } from './Textarea'

export interface InlineEditModalProps {
  open: boolean
  onClose: () => void
  onConfirm: (value: string) => void
  title: string
  description?: string
  label?: string
  placeholder?: string
  initialValue?: string
  confirmLabel?: string
  cancelLabel?: string
  maxLength?: number
  rows?: number
  required?: boolean
}

export const InlineEditModal: React.FC<InlineEditModalProps> = ({
  open,
  onClose,
  onConfirm,
  title,
  description,
  label,
  placeholder,
  initialValue = '',
  confirmLabel = 'Confirm',
  cancelLabel = 'Cancel',
  maxLength = 2000,
  rows = 4,
  required = true,
}) => {
  const [value, setValue] = useState(initialValue)
  const textareaRef = useRef<HTMLTextAreaElement>(null)

  useEffect(() => {
    if (open) {
      setValue(initialValue)
      // Focus textarea after modal animation
      const timeoutId = setTimeout(() => {
        textareaRef.current?.focus()
      }, 100)
      return () => clearTimeout(timeoutId)
    }
  }, [open, initialValue])

  const handleConfirm = useCallback(() => {
    const trimmed = value.trim()
    if (required && !trimmed) return
    onConfirm(trimmed)
    onClose()
  }, [value, required, onConfirm, onClose])

  const handleKeyDown = useCallback(
    (e: React.KeyboardEvent) => {
      if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) {
        e.preventDefault()
        handleConfirm()
      }
    },
    [handleConfirm]
  )

  const isValid = !required || value.trim().length > 0

  return (
    <Modal open={open} onClose={onClose} title={title} description={description} size="md">
      <ModalBody>
        {label && (
          <label className="block text-sm font-medium text-surface-700 dark:text-surface-300 mb-1.5">
            {label}
          </label>
        )}
        <Textarea
          ref={textareaRef}
          value={value}
          onChange={(e) => setValue(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder={placeholder}
          rows={rows}
          maxLength={maxLength}
          className="w-full"
        />
        <div className="flex justify-between mt-1.5 text-xs text-surface-400">
          <span>{value.length > 0 ? `${value.length}/${maxLength}` : ''}</span>
          <span className="text-surface-400">Cmd+Enter to confirm</span>
        </div>
      </ModalBody>
      <ModalFooter>
        <Button variant="ghost" size="sm" onClick={onClose}>
          {cancelLabel}
        </Button>
        <Button variant="primary" size="sm" onClick={handleConfirm} disabled={!isValid}>
          {confirmLabel}
        </Button>
      </ModalFooter>
    </Modal>
  )
}
