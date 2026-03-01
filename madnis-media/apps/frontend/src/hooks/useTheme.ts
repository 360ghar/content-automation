import { useThemeStore } from '../stores/themeStore'
import type { Theme } from '../types'

interface UseThemeReturn {
  theme: Theme
  resolvedTheme: 'light' | 'dark'
  setTheme: (theme: Theme) => void
  toggleTheme: () => void
}

const useTheme = (): UseThemeReturn => {
  const { theme, resolvedTheme, setTheme, toggleTheme } = useThemeStore()

  return {
    theme,
    resolvedTheme,
    setTheme,
    toggleTheme,
  }
}

export { useTheme }
