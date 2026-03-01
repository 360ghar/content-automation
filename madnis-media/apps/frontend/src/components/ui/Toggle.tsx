import { forwardRef } from 'react'
import * as SwitchPrimitive from '@radix-ui/react-switch'
import { cn } from '../../lib/utils'

export interface ToggleProps {
  label?: string
  checked?: boolean
  disabled?: boolean
  onChange?: (checked: boolean) => void
  size?: 'sm' | 'md' | 'lg'
  className?: string
  id?: string
}

const Toggle = forwardRef<HTMLButtonElement, ToggleProps>(
  ({ label, checked = false, disabled = false, onChange, size = 'md', className, id }, ref) => {
    const toggleId = id || `toggle-${Math.random().toString(36).substr(2, 9)}`

    const sizes = {
      sm: {
        root: 'h-5 w-9',
        thumb: 'h-4 w-4 data-[state=checked]:translate-x-4',
      },
      md: {
        root: 'h-6 w-11',
        thumb: 'h-5 w-5 data-[state=checked]:translate-x-5',
      },
      lg: {
        root: 'h-7 w-14',
        thumb: 'h-6 w-6 data-[state=checked]:translate-x-7',
      },
    }

    return (
      <div className={cn('flex items-center gap-2.5', className)}>
        <SwitchPrimitive.Root
          ref={ref}
          id={toggleId}
          checked={checked}
          onCheckedChange={onChange}
          disabled={disabled}
          className={cn(
            'relative inline-flex shrink-0 rounded-full border-2 border-transparent',
            'transition-all duration-200 ease-smooth cursor-pointer',
            'focus:outline-none focus:ring-2 focus:ring-primary-500/50 focus:ring-offset-2',
            'disabled:opacity-50 disabled:cursor-not-allowed',
            'data-[state=checked]:bg-primary-600 dark:data-[state=checked]:bg-primary-500',
            'data-[state=unchecked]:bg-surface-200 dark:data-[state=unchecked]:bg-surface-700',
            sizes[size].root
          )}
        >
          <SwitchPrimitive.Thumb
            className={cn(
              'pointer-events-none block rounded-full bg-white',
              'shadow-lg dark:shadow-black/50',
              'ring-0 transition-transform duration-200 ease-smooth',
              'data-[state=unchecked]:translate-x-0',
              sizes[size].thumb
            )}
          />
        </SwitchPrimitive.Root>
        {label && (
          <label
            htmlFor={toggleId}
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

Toggle.displayName = 'Toggle'

export { Toggle }
