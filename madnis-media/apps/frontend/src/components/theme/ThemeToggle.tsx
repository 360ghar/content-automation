import React from 'react'
import * as DropdownMenuPrimitive from '@radix-ui/react-dropdown-menu'
import { cn } from '../../lib/utils'
import { useThemeStore } from '../../stores/themeStore'
import type { Theme } from '../../types'

interface ThemeToggleProps {
  className?: string
  size?: 'sm' | 'md' | 'lg'
  variant?: 'dropdown' | 'button-group'
}

const SunIcon = ({ className }: { className?: string }) => (
  <svg
    xmlns="http://www.w3.org/2000/svg"
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    strokeWidth="2"
    strokeLinecap="round"
    strokeLinejoin="round"
    className={className}
  >
    <circle cx="12" cy="12" r="4" />
    <path d="M12 2v2" />
    <path d="M12 20v2" />
    <path d="m4.93 4.93 1.41 1.41" />
    <path d="m17.66 17.66 1.41 1.41" />
    <path d="M2 12h2" />
    <path d="M20 12h2" />
    <path d="m6.34 17.66-1.41 1.41" />
    <path d="m19.07 4.93-1.41 1.41" />
  </svg>
)

const MoonIcon = ({ className }: { className?: string }) => (
  <svg
    xmlns="http://www.w3.org/2000/svg"
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    strokeWidth="2"
    strokeLinecap="round"
    strokeLinejoin="round"
    className={className}
  >
    <path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z" />
  </svg>
)

const MonitorIcon = ({ className }: { className?: string }) => (
  <svg
    xmlns="http://www.w3.org/2000/svg"
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    strokeWidth="2"
    strokeLinecap="round"
    strokeLinejoin="round"
    className={className}
  >
    <rect width="20" height="14" x="2" y="3" rx="2" />
    <line x1="8" x2="16" y1="21" y2="21" />
    <line x1="12" x2="12" y1="17" y2="21" />
  </svg>
)

const CheckIcon = ({ className }: { className?: string }) => (
  <svg
    xmlns="http://www.w3.org/2000/svg"
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    strokeWidth="2"
    strokeLinecap="round"
    strokeLinejoin="round"
    className={className}
  >
    <polyline points="20 6 9 17 4 12" />
  </svg>
)

const themeOptions: { value: Theme; label: string; icon: React.ReactNode }[] = [
  { value: 'light', label: 'Light', icon: <SunIcon className="h-4 w-4" /> },
  { value: 'dark', label: 'Dark', icon: <MoonIcon className="h-4 w-4" /> },
  { value: 'system', label: 'System', icon: <MonitorIcon className="h-4 w-4" /> },
]

const ThemeToggle: React.FC<ThemeToggleProps> = ({
  className,
  size = 'md',
  variant = 'dropdown',
}) => {
  const { theme, resolvedTheme, setTheme } = useThemeStore()

  const currentIcon =
    theme === 'system' ? (
      <MonitorIcon className="h-4 w-4" />
    ) : theme === 'dark' ? (
      <MoonIcon className="h-4 w-4" />
    ) : (
      <SunIcon className="h-4 w-4" />
    )

  const sizeClasses = {
    sm: 'h-8 w-8',
    md: 'h-9 w-9',
    lg: 'h-10 w-10',
  }

  if (variant === 'button-group') {
    return (
      <div
        className={cn(
          'inline-flex items-center rounded-lg border border-neutral-200 bg-white p-1 dark:border-neutral-700 dark:bg-dark-surface',
          className
        )}
      >
        {themeOptions.map((option) => (
          <button
            key={option.value}
            onClick={() => setTheme(option.value)}
            className={cn(
              'inline-flex items-center justify-center rounded-md transition-all duration-200',
              sizeClasses[size],
              theme === option.value
                ? 'bg-primary-500 text-white shadow-sm'
                : 'text-neutral-500 hover:bg-neutral-100 hover:text-neutral-700 dark:text-neutral-400 dark:hover:bg-dark-elevated dark:hover:text-neutral-200'
            )}
            title={option.label}
          >
            {option.icon}
          </button>
        ))}
      </div>
    )
  }

  return (
    <DropdownMenuPrimitive.Root>
      <DropdownMenuPrimitive.Trigger asChild>
        <button
          className={cn(
            'inline-flex items-center justify-center rounded-lg transition-all duration-200',
            'text-neutral-600 hover:bg-neutral-100 hover:text-neutral-900',
            'dark:text-neutral-400 dark:hover:bg-dark-elevated dark:hover:text-neutral-100',
            'focus:outline-none focus:ring-2 focus:ring-primary-500/50',
            sizeClasses[size],
            className
          )}
          title={`Theme: ${theme}${theme === 'system' ? ` (${resolvedTheme})` : ''}`}
        >
          {currentIcon}
        </button>
      </DropdownMenuPrimitive.Trigger>

      <DropdownMenuPrimitive.Portal>
        <DropdownMenuPrimitive.Content
          align="end"
          sideOffset={4}
          className={cn(
            'z-50 min-w-[160px] rounded-xl p-1.5',
            'bg-white dark:bg-dark-surface',
            'border border-neutral-200 dark:border-neutral-700',
            'shadow-lg',
            'animate-scale-in'
          )}
        >
          {themeOptions.map((option) => (
            <DropdownMenuPrimitive.Item
              key={option.value}
              onClick={() => setTheme(option.value)}
              className={cn(
                'relative flex items-center gap-3 rounded-lg px-3 py-2 text-sm',
                'outline-none cursor-pointer transition-colors duration-150',
                'focus:bg-neutral-100 dark:focus:bg-dark-elevated',
                'text-neutral-700 dark:text-neutral-300'
              )}
            >
              <span className="flex-shrink-0">{option.icon}</span>
              <span className="flex-1">{option.label}</span>
              {theme === option.value && (
                <CheckIcon className="h-4 w-4 text-primary-500" />
              )}
            </DropdownMenuPrimitive.Item>
          ))}
        </DropdownMenuPrimitive.Content>
      </DropdownMenuPrimitive.Portal>
    </DropdownMenuPrimitive.Root>
  )
}

export { ThemeToggle }
export type { ThemeToggleProps }