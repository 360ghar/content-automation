import React, { forwardRef, useState, useEffect, useRef, useImperativeHandle } from 'react'
import { cn } from '../../lib/utils'

export interface TextareaProps extends React.TextareaHTMLAttributes<HTMLTextAreaElement> {
  label?: string
  error?: string
  hint?: string
  autoGrow?: boolean
  showCount?: boolean
  minRows?: number
  maxRows?: number
}

const Textarea = forwardRef<HTMLTextAreaElement, TextareaProps>(
  (
    {
      className,
      label,
      error,
      hint,
      autoGrow = false,
      showCount = false,
      minRows = 3,
      maxRows = 10,
      value,
      defaultValue,
      onChange,
      id,
      maxLength,
      ...props
    },
    ref
  ) => {
    const textareaId = id || `textarea-${Math.random().toString(36).substr(2, 9)}`
    const internalRef = useRef<HTMLTextAreaElement | null>(null)
    const [charCount, setCharCount] = useState(0)

    useImperativeHandle(ref, () => internalRef.current as HTMLTextAreaElement)

    useEffect(() => {
      if (value !== undefined) {
        setCharCount(String(value).length)
      } else if (defaultValue !== undefined) {
        setCharCount(String(defaultValue).length)
      }
    }, [value, defaultValue])

    useEffect(() => {
      if (autoGrow && internalRef.current) {
        internalRef.current.style.height = 'auto'
        const lineHeight = parseInt(getComputedStyle(internalRef.current).lineHeight) || 20
        const minHeight = lineHeight * minRows
        const maxHeight = lineHeight * maxRows
        const scrollHeight = internalRef.current.scrollHeight
        internalRef.current.style.height = `${Math.min(Math.max(scrollHeight, minHeight), maxHeight)}px`
      }
    }, [charCount, autoGrow, minRows, maxRows])

    const handleChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
      setCharCount(e.target.value.length)
      onChange?.(e)
    }

    return (
      <div className="w-full">
        {label && (
          <label
            htmlFor={textareaId}
            className="block text-sm font-medium text-surface-700 dark:text-surface-200 mb-1.5"
          >
            {label}
          </label>
        )}
        <div className="relative">
          <textarea
            ref={internalRef}
            id={textareaId}
            value={value}
            defaultValue={defaultValue}
            onChange={handleChange}
            maxLength={maxLength}
            className={cn(
              'w-full rounded-xl border bg-white dark:bg-surface-900 text-surface-900 dark:text-surface-100',
              'px-4 py-3 text-sm transition-all duration-200 ease-smooth resize-none',
              'placeholder:text-surface-400 dark:placeholder:text-surface-500',
              'focus:outline-none focus:ring-2 focus:ring-primary-500/50 focus:border-primary-500',
              'disabled:opacity-50 disabled:cursor-not-allowed disabled:bg-surface-50 dark:disabled:bg-surface-800',
              error
                ? 'border-error-500 focus:ring-error-500/50 focus:border-error-500'
                : 'border-surface-300 dark:border-surface-700 hover:border-surface-400 dark:hover:border-surface-600',
              className
            )}
            rows={autoGrow ? minRows : undefined}
            aria-invalid={error ? 'true' : 'false'}
            aria-describedby={error ? `${textareaId}-error` : hint ? `${textareaId}-hint` : undefined}
            {...props}
          />
        </div>
        <div className="flex justify-between mt-1.5">
          <div>
            {error && (
              <p id={`${textareaId}-error`} className="text-sm text-error-600 dark:text-error-400 animate-fade-in">
                {error}
              </p>
            )}
            {hint && !error && (
              <p id={`${textareaId}-hint`} className="text-sm text-surface-500 dark:text-surface-400">
                {hint}
              </p>
            )}
          </div>
          {showCount && (
            <p className="text-sm text-surface-400 ml-auto shrink-0">
              {charCount}
              {maxLength && ` / ${maxLength}`}
            </p>
          )}
        </div>
      </div>
    )
  }
)

Textarea.displayName = 'Textarea'

export { Textarea }
