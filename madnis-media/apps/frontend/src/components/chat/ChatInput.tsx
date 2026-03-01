import React, { useState, useRef, useEffect, useCallback } from 'react'
import { cn } from '../../lib/utils'
import { Button } from '../ui/Button'
import { Send } from 'lucide-react'

interface ChatInputProps {
  onSend: (message: string) => void
  disabled?: boolean
  placeholder?: string
  maxLength?: number
  showCharacterCount?: boolean
  className?: string
}

const ChatInput: React.FC<ChatInputProps> = ({
  onSend,
  disabled = false,
  placeholder = 'Type your message...',
  maxLength = 2000,
  showCharacterCount = true,
  className,
}) => {
  const [message, setMessage] = useState('')
  const textareaRef = useRef<HTMLTextAreaElement>(null)
  const characterCountThreshold = 500

  const adjustHeight = useCallback(() => {
    const textarea = textareaRef.current
    if (textarea) {
      textarea.style.height = 'auto'
      const lineHeight = parseInt(getComputedStyle(textarea).lineHeight) || 24
      const maxHeight = lineHeight * 4
      textarea.style.height = `${Math.min(textarea.scrollHeight, maxHeight)}px`
    }
  }, [])

  useEffect(() => {
    adjustHeight()
  }, [message, adjustHeight])

  const handleSubmit = () => {
    const trimmed = message.trim()
    if (trimmed && !disabled) {
      onSend(trimmed)
      setMessage('')
      if (textareaRef.current) {
        textareaRef.current.style.height = 'auto'
      }
    }
  }

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSubmit()
    }
  }

  const handleChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    const value = e.target.value
    if (value.length <= maxLength) {
      setMessage(value)
    }
  }

  const characterCount = message.length
  const showCounter = showCharacterCount && characterCount >= characterCountThreshold
  const isOverLimit = characterCount >= maxLength

  return (
    <div className={cn('relative', className)}>
      <div className="flex items-end gap-3 bg-white dark:bg-surface-900 border border-surface-300 dark:border-surface-700 rounded-2xl p-3 transition-colors focus-within:border-primary-500 dark:focus-within:border-primary-500">
        <textarea
          ref={textareaRef}
          value={message}
          onChange={handleChange}
          onKeyDown={handleKeyDown}
          placeholder={placeholder}
          disabled={disabled}
          rows={1}
          className={cn(
            'flex-1 resize-none bg-transparent text-surface-900 dark:text-surface-100',
            'placeholder:text-surface-400 dark:placeholder:text-surface-500',
            'focus:outline-none disabled:opacity-50',
            'text-sm leading-6'
          )}
        />
        <div className="flex items-center gap-2 shrink-0">
          {showCounter && (
            <span
              className={cn(
                'text-xs tabular-nums',
                isOverLimit ? 'text-error-500' : 'text-surface-400 dark:text-surface-500'
              )}
            >
              {characterCount}/{maxLength}
            </span>
          )}
          <Button
            variant="primary"
            size="sm"
            onClick={handleSubmit}
            disabled={disabled || !message.trim()}
            className="h-8 w-8 p-0"
            aria-label="Send message"
          >
            <Send className="h-4 w-4" />
          </Button>
        </div>
      </div>
    </div>
  )
}

export { ChatInput }