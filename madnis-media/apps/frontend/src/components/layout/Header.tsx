import { useState, useEffect } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Search, Bell, Moon, Sun, Monitor, User, Settings, LogOut } from 'lucide-react'
import { cn } from '../../lib/utils'
import { useAuthStore } from '../../stores/authStore'
import { useThemeStore } from '../../stores/themeStore'
import { Avatar } from '../ui/Avatar'
import { Dropdown } from '../ui/Dropdown'

const Header: React.FC = () => {
  const [scrolled, setScrolled] = useState(false)
  const [searchExpanded, setSearchExpanded] = useState(false)
  const [searchQuery, setSearchQuery] = useState('')
  const { user, logout } = useAuthStore()
  const { resolvedTheme, setTheme } = useThemeStore()
  const navigate = useNavigate()

  useEffect(() => {
    const handleScroll = () => {
      setScrolled(window.scrollY > 0)
    }
    window.addEventListener('scroll', handleScroll)
    return () => window.removeEventListener('scroll', handleScroll)
  }, [])

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault()
    if (searchQuery.trim()) {
      navigate(`/search?q=${encodeURIComponent(searchQuery)}`)
    }
  }

  const handleLogout = async () => {
    await logout()
    navigate('/login')
  }

  const themeItems = [
    { label: 'Light', icon: <Sun className="h-4 w-4" />, onClick: () => setTheme('light') },
    { label: 'Dark', icon: <Moon className="h-4 w-4" />, onClick: () => setTheme('dark') },
    { label: 'System', icon: <Monitor className="h-4 w-4" />, onClick: () => setTheme('system') },
  ]

  const notificationItems = [
    { label: 'No new notifications', disabled: true },
  ]

  const userItems = [
    { label: 'Profile', icon: <User className="h-4 w-4" />, onClick: () => navigate('/profile') },
    { label: 'Settings', icon: <Settings className="h-4 w-4" />, onClick: () => navigate('/settings') },
    'separator' as const,
    { label: 'Logout', icon: <LogOut className="h-4 w-4" />, onClick: handleLogout, destructive: true },
  ]

  return (
    <header
      className={cn(
        'sticky top-0 z-50 w-full transition-all duration-200',
        'bg-white/80 dark:bg-dark-bg/80 backdrop-blur-md',
        scrolled ? 'shadow-soft border-b border-neutral-200 dark:border-neutral-800' : 'border-b border-transparent'
      )}
    >
      <div className="flex h-16 items-center justify-between px-4 md:px-6">
        <Link to="/dashboard" className="flex items-center gap-2">
          <div className="h-8 w-8 rounded-lg bg-gradient-to-br from-primary-500 to-primary-700 flex items-center justify-center">
            <span className="text-white font-bold text-sm">M</span>
          </div>
          <span className="text-lg font-semibold text-neutral-800 dark:text-neutral-100 hidden sm:block">
            Madnis Media
          </span>
        </Link>

        <form
          onSubmit={handleSearch}
          className={cn(
            'relative transition-all duration-300 ease-smooth',
            searchExpanded ? 'w-64 md:w-80' : 'w-48 md:w-56'
          )}
        >
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-neutral-400" />
          <input
            type="text"
            placeholder="Search..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            onFocus={() => setSearchExpanded(true)}
            onBlur={() => setSearchExpanded(false)}
            className={cn(
              'w-full h-10 pl-10 pr-4 rounded-xl',
              'bg-neutral-100 dark:bg-dark-surface border border-transparent',
              'text-neutral-800 dark:text-neutral-100 placeholder-neutral-400',
              'focus:outline-none focus:ring-2 focus:ring-primary-500/50 focus:border-primary-500 focus:bg-white dark:focus:bg-dark-elevated',
              'transition-all duration-200'
            )}
          />
        </form>

        <div className="flex items-center gap-2 md:gap-4">
          <Dropdown
            trigger={
              <button
                className={cn(
                  'relative p-2 rounded-xl transition-colors',
                  'text-neutral-500 hover:text-neutral-700 hover:bg-neutral-100',
                  'dark:text-neutral-400 dark:hover:text-neutral-200 dark:hover:bg-dark-surface'
                )}
                aria-label="Notifications"
              >
                <Bell className="h-5 w-5" />
                <span className="absolute top-1 right-1 h-2 w-2 rounded-full bg-error-500" />
              </button>
            }
            items={notificationItems}
            align="end"
          />

          <Dropdown
            trigger={
              <button
                className={cn(
                  'p-2 rounded-xl transition-colors',
                  'text-neutral-500 hover:text-neutral-700 hover:bg-neutral-100',
                  'dark:text-neutral-400 dark:hover:text-neutral-200 dark:hover:bg-dark-surface'
                )}
              >
                {resolvedTheme === 'dark' ? <Moon className="h-5 w-5" /> : <Sun className="h-5 w-5" />}
              </button>
            }
            items={themeItems}
            align="end"
          />

          <Dropdown
            trigger={
              <button className="flex items-center gap-2 p-1 rounded-xl hover:bg-neutral-100 dark:hover:bg-dark-surface transition-colors">
                <Avatar
                  src={user?.avatar_url || undefined}
                  name={user?.full_name || 'User'}
                  size="sm"
                />
              </button>
            }
            items={userItems}
            align="end"
          />
        </div>
      </div>
    </header>
  )
}

export { Header }
