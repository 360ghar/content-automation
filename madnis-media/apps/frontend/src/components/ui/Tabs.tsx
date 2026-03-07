import React, { useState } from 'react'
import * as TabsPrimitive from '@radix-ui/react-tabs'
import { cn } from '../../lib/utils'

export interface TabItem {
  value: string
  label: string
  icon?: React.ReactNode
  disabled?: boolean
}

export interface TabsProps {
  items: TabItem[]
  defaultValue?: string
  value?: string
  onChange?: (value: string) => void
  children: React.ReactNode
  variant?: 'line' | 'pills'
  className?: string
}

const Tabs: React.FC<TabsProps> = ({
  items,
  defaultValue,
  value,
  onChange,
  children,
  variant = 'line',
  className,
}) => {
  const [selectedValue, setSelectedValue] = useState(value || defaultValue || items[0]?.value)
  const resolvedValue = value ?? selectedValue

  const handleValueChange = (newValue: string) => {
    if (value === undefined) {
      setSelectedValue(newValue)
    }
    onChange?.(newValue)
  }

  return (
    <TabsPrimitive.Root
      value={resolvedValue}
      onValueChange={handleValueChange}
      className={cn('w-full', className)}
    >
      <TabsPrimitive.List
        className={cn(
          'flex',
          variant === 'line'
            ? 'border-b border-surface-200 dark:border-surface-700 gap-1'
            : 'gap-1 bg-surface-100 dark:bg-surface-800 p-1 rounded-xl'
        )}
      >
        {items.map((item) => (
          <TabsPrimitive.Trigger
            key={item.value}
            value={item.value}
            disabled={item.disabled}
            className={cn(
              'relative flex items-center gap-2 px-4 py-2 text-sm font-medium transition-all duration-200',
              'focus:outline-none focus-visible:ring-2 focus-visible:ring-primary-500/50 focus-visible:ring-offset-2',
              'disabled:opacity-50 disabled:cursor-not-allowed',
              variant === 'line'
                ? cn(
                    '-mb-px rounded-t-lg',
                    'text-surface-500 dark:text-surface-400 hover:text-surface-700 dark:hover:text-surface-200',
                    'data-[state=active]:text-primary-600 dark:data-[state=active]:text-primary-400',
                    'data-[state=active]:border-b-2 data-[state=active]:border-primary-500',
                    'data-[state=active]:bg-surface-50 dark:data-[state=active]:bg-surface-800/50'
                  )
                : cn(
                    'rounded-lg',
                    'text-surface-600 dark:text-surface-300 hover:text-surface-900 dark:hover:text-surface-100',
                    'data-[state=active]:bg-white dark:data-[state=active]:bg-surface-900',
                    'data-[state=active]:text-surface-900 dark:data-[state=active]:text-surface-100',
                    'data-[state=active]:shadow-sm dark:data-[state=active]:shadow-none'
                  )
            )}
          >
            {item.icon && <span className="h-4 w-4">{item.icon}</span>}
            {item.label}
          </TabsPrimitive.Trigger>
        ))}
      </TabsPrimitive.List>
      {children}
    </TabsPrimitive.Root>
  )
}

const TabsContent: React.FC<{ value: string; children: React.ReactNode; className?: string }> = ({
  value,
  children,
  className,
}) => (
  <TabsPrimitive.Content
    value={value}
    className={cn('mt-4 focus:outline-none animate-fade-in', className)}
  >
    {children}
  </TabsPrimitive.Content>
)

export { Tabs, TabsContent }
