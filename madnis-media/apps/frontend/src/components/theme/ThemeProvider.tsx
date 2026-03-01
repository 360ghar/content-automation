import React, { useEffect, useMemo } from 'react'
import { useThemeStore } from '@/stores/themeStore'
import { useSystemTheme } from '@/hooks/useSystemTheme'
import type { Theme } from '@/types'

interface ThemeProviderProps {
  children: React.ReactNode
  defaultTheme?: Theme
  storageKey?: string
}

const ThemeProvider: React.FC<ThemeProviderProps> = ({
  children,
  defaultTheme = 'system',
  storageKey = 'theme-storage',
}) => {
  const { theme, setTheme } = useThemeStore()
  const systemTheme = useSystemTheme()

  useEffect(() => {
    const stored = localStorage.getItem(storageKey)
    if (!stored) {
      setTheme(defaultTheme)
    }
  }, [defaultTheme, storageKey, setTheme])

  const resolvedTheme = useMemo(() => {
    if (theme === 'system') {
      return systemTheme
    }
    return theme
  }, [theme, systemTheme])

  useEffect(() => {
    const root = document.documentElement
    root.classList.remove('light', 'dark')
    root.classList.add(resolvedTheme)

    const metaThemeColor = document.querySelector('meta[name="theme-color"]')
    if (metaThemeColor) {
      metaThemeColor.setAttribute(
        'content',
        resolvedTheme === 'dark' ? '#0A0A0B' : '#FFFFFF'
      )
    }
  }, [resolvedTheme])

  useEffect(() => {
    if (theme === 'system') {
      const root = document.documentElement
      root.classList.remove('light', 'dark')
      root.classList.add(systemTheme)
    }
  }, [systemTheme, theme])

  return (
    <ThemeContext.Provider value={{ theme, resolvedTheme, setTheme }}>
      {children}
    </ThemeContext.Provider>
  )
}

interface ThemeContextValue {
  theme: Theme
  resolvedTheme: 'light' | 'dark'
  setTheme: (theme: Theme) => void
}

const ThemeContext = React.createContext<ThemeContextValue | undefined>(undefined)

const useThemeContext = () => {
  const context = React.useContext(ThemeContext)
  if (!context) {
    throw new Error('useThemeContext must be used within a ThemeProvider')
  }
  return context
}

export { ThemeProvider, ThemeContext, useThemeContext }
export type { ThemeProviderProps, ThemeContextValue }