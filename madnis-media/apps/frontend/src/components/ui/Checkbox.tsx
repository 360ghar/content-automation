import { forwardRef, useEffect, useState } from 'react'
import * as CheckboxPrimitive from '@radix-ui/react-checkbox'
import { cn } from '../../lib/utils'

export interface CheckboxProps {
  label?: string
  checked?: boolean
  indeterminate?: boolean
  disabled?: boolean
  onChange?: (checked: boolean) => void
  className?: string
  id?: string
}

const Checkbox = forwardRef<HTMLButtonElement, CheckboxProps>(
  ({ label, checked = false, indeterminate = false, disabled = false, onChange, className, id }, ref) => {
    const checkboxId = id || `checkbox-${Math.random().toString(36).substr(2, 9)}`
    const [isChecked, setIsChecked] = useState(checked)

    useEffect(() => {
      setIsChecked(checked)
    }, [checked])

    const handleCheckedChange = (newChecked: boolean | 'indeterminate') => {
      const value = newChecked === true
      setIsChecked(value)
      onChange?.(value)
    }

    return (
      <div className={cn('flex items-center gap-2.5', className)}>
        <CheckboxPrimitive.Root
          ref={ref}
          id={checkboxId}
          checked={indeterminate ? 'indeterminate' : isChecked}
          onCheckedChange={handleCheckedChange}
          disabled={disabled}
          className={cn(
            'h-5 w-5 shrink-0 rounded-md border-2 transition-all duration-200 ease-smooth',
            'focus:outline-none focus:ring-2 focus:ring-primary-500/50 focus:ring-offset-2',
            'disabled:opacity-50 disabled:cursor-not-allowed',
            isChecked || indeterminate
              ? 'bg-primary-600 border-primary-600 dark:bg-primary-500 dark:border-primary-500'
              : 'bg-white dark:bg-surface-900 border-surface-300 dark:border-surface-600 hover:border-primary-500'
          )}
        >
          <CheckboxPrimitive.Indicator className="flex items-center justify-center text-white">
            {indeterminate ? (
              <svg className="h-3 w-3" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={3} d="M5 12h14" />
              </svg>
            ) : (
              <svg className="h-3.5 w-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={3} d="M5 13l4 4L19 7" />
              </svg>
            )}
          </CheckboxPrimitive.Indicator>
        </CheckboxPrimitive.Root>
        {label && (
          <label
            htmlFor={checkboxId}
            className={cn(
              'text-sm font-medium select-none cursor-pointer',
              disabled
                ? 'text-surface-400 dark:text-surface-500 cursor-not-allowed'
                : 'text-surface-700 dark:text-surface-200'
            )}
          >
            {label}
          </label>
        )}
      </div>
    )
  }
)

Checkbox.displayName = 'Checkbox'

export { Checkbox }
