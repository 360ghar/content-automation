import React from 'react'
import * as DropdownMenuPrimitive from '@radix-ui/react-dropdown-menu'
import { cn } from '../../lib/utils'

export interface DropdownItem {
  label: string
  icon?: React.ReactNode
  shortcut?: string
  disabled?: boolean
  destructive?: boolean
  onClick?: () => void
}

export interface DropdownProps {
  trigger: React.ReactNode
  items: (DropdownItem | 'separator')[]
  align?: 'start' | 'center' | 'end'
  side?: 'top' | 'right' | 'bottom' | 'left'
  className?: string
}

const Dropdown: React.FC<DropdownProps> = ({
  trigger,
  items,
  align = 'end',
  side = 'bottom',
  className,
}) => {
  return (
    <DropdownMenuPrimitive.Root>
      <DropdownMenuPrimitive.Trigger asChild>{trigger}</DropdownMenuPrimitive.Trigger>

      <DropdownMenuPrimitive.Portal>
        <DropdownMenuPrimitive.Content
          align={align}
          side={side}
          sideOffset={4}
          className={cn(
            'z-50 min-w-[180px] rounded-xl p-1.5',
            'bg-white dark:bg-surface-900',
            'border border-surface-200 dark:border-surface-800',
            'shadow-soft-lg',
            'animate-scale-in',
            className
          )}
        >
          {items.map((item, index) => {
            if (item === 'separator') {
              return (
                <DropdownMenuPrimitive.Separator
                  key={index}
                  className="my-1 h-px bg-surface-200 dark:bg-surface-700"
                />
              )
            }

            return (
              <DropdownMenuPrimitive.Item
                key={index}
                disabled={item.disabled}
                onClick={item.onClick}
                className={cn(
                  'relative flex items-center gap-2 rounded-lg px-3 py-2 text-sm',
                  'text-surface-900 dark:text-surface-100',
                  'outline-none cursor-pointer transition-colors duration-150',
                  'focus:bg-surface-100 dark:focus:bg-surface-800',
                  'data-[disabled]:opacity-50 data-[disabled]:cursor-not-allowed',
                  item.destructive &&
                    'text-error-600 dark:text-error-400 focus:bg-error-50 dark:focus:bg-error-900/20'
                )}
              >
                {item.icon && <span className="h-4 w-4">{item.icon}</span>}
                <span className="flex-1">{item.label}</span>
                {item.shortcut && (
                  <span className="text-xs text-surface-400 dark:text-surface-500 font-mono">
                    {item.shortcut}
                  </span>
                )}
              </DropdownMenuPrimitive.Item>
            )
          })}
        </DropdownMenuPrimitive.Content>
      </DropdownMenuPrimitive.Portal>
    </DropdownMenuPrimitive.Root>
  )
}

export { Dropdown }
