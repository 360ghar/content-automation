import { create } from 'zustand'
import { persist, devtools } from 'zustand/middleware'
import type { Theme } from '../types'

interface ThemeState {
  theme: Theme
  resolvedTheme: 'light' | 'dark'
  setTheme: (theme: Theme) => void
  toggleTheme: () => void
}

function getSystemTheme(): 'light' | 'dark' {
  if (typeof window === 'undefined') return 'dark'
  return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
}

function resolveTheme(theme: Theme): 'light' | 'dark' {
  if (theme === 'system') {
    return getSystemTheme()
  }
  return theme
}

function applyTheme(resolvedTheme: 'light' | 'dark'): void {
  if (typeof document === 'undefined') return
  
  const root = document.documentElement
  root.classList.remove('light', 'dark')
  root.classList.add(resolvedTheme)
  
  const metaThemeColor = document.querySelector('meta[name="theme-color"]')
  if (metaThemeColor) {
    metaThemeColor.setAttribute(
      'content',
      resolvedTheme === 'dark' ? '#0f172a' : '#ffffff'
    )
  }
}

export const useThemeStore = create<ThemeState>()(
  devtools(
    persist(
      (set, get) => ({
        theme: 'system',
        resolvedTheme: getSystemTheme(),

        setTheme: (theme) => {
          const resolvedTheme = resolveTheme(theme)
          applyTheme(resolvedTheme)
          set({ theme, resolvedTheme })
        },

        toggleTheme: () => {
          const { theme, resolvedTheme } = get()
          
          if (theme === 'system') {
            const newTheme = resolvedTheme === 'dark' ? 'light' : 'dark'
            const newResolved = resolveTheme(newTheme)
            applyTheme(newResolved)
            set({ theme: newTheme, resolvedTheme: newResolved })
          } else {
            const newTheme = theme === 'dark' ? 'light' : 'dark'
            applyTheme(newTheme)
            set({ theme: newTheme, resolvedTheme: newTheme })
          }
        },
      }),
      {
        name: 'theme-storage',
        onRehydrateStorage: () => (state) => {
          if (state) {
            const resolvedTheme = resolveTheme(state.theme)
            applyTheme(resolvedTheme)
            state.resolvedTheme = resolvedTheme
          }
        },
      }
    ),
    { name: 'ThemeStore' }
  )
)

if (typeof window !== 'undefined') {
  const mediaQuery = window.matchMedia('(prefers-color-scheme: dark)')
  mediaQuery.addEventListener('change', (e) => {
    const state = useThemeStore.getState()
    if (state.theme === 'system') {
      const resolvedTheme = e.matches ? 'dark' : 'light'
      applyTheme(resolvedTheme)
      useThemeStore.setState({ resolvedTheme })
    }
  })
}
