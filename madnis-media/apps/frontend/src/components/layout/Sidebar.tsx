import React from 'react'
import { NavLink, useLocation } from 'react-router-dom'
import {
  LayoutDashboard,
  FolderPlus,
  Settings,
  HelpCircle,
  ChevronLeft,
  ChevronRight,
  Video,
  FileVideo,
  Sparkles,
} from 'lucide-react'
import { cn } from '../../lib/utils'
import { useUIStore } from '../../stores/uiStore'
import { Tooltip } from '../ui/Tooltip'

interface NavItem {
  label: string
  icon: React.ReactNode
  path: string
}

const mainNavItems: NavItem[] = [
  { label: 'Dashboard', icon: <LayoutDashboard className="h-5 w-5" />, path: '/dashboard' },
  { label: 'New Project', icon: <FolderPlus className="h-5 w-5" />, path: '/project/new' },
  { label: 'Videos', icon: <Video className="h-5 w-5" />, path: '/videos' },
  { label: 'Templates', icon: <FileVideo className="h-5 w-5" />, path: '/templates' },
  { label: 'AI Studio', icon: <Sparkles className="h-5 w-5" />, path: '/ai-studio' },
]

const bottomNavItems: NavItem[] = [
  { label: 'Settings', icon: <Settings className="h-5 w-5" />, path: '/settings' },
  { label: 'Help', icon: <HelpCircle className="h-5 w-5" />, path: '/help' },
]

interface SidebarProps {
  className?: string
}

const Sidebar: React.FC<SidebarProps> = ({ className }) => {
  const { sidebarCollapsed, toggleSidebarCollapsed } = useUIStore()
  const location = useLocation()

  const renderNavItem = (item: NavItem) => {
    const isActive = location.pathname === item.path

    const navLink = (
      <NavLink
        to={item.path}
        className={cn(
          'flex items-center gap-3 px-3 py-2.5 rounded-xl transition-all duration-200',
          'text-neutral-600 dark:text-neutral-400',
          'hover:bg-neutral-100 dark:hover:bg-surface-900 hover:text-neutral-800 dark:hover:text-neutral-200',
          isActive && [
            'bg-primary-50 dark:bg-primary-900/20 text-primary-600 dark:text-primary-400',
            'font-medium',
            'before:absolute before:left-0 before:top-1/2 before:-translate-y-1/2',
            'before:w-1 before:h-6 before:rounded-full before:bg-primary-500',
          ],
          sidebarCollapsed && 'justify-center px-2',
          isActive && 'relative'
        )}
      >
        <span className={cn('shrink-0', isActive && 'text-primary-500')}>{item.icon}</span>
        <span
          className={cn(
            'whitespace-nowrap transition-all duration-200 overflow-hidden',
            sidebarCollapsed ? 'w-0 opacity-0' : 'w-auto opacity-100'
          )}
        >
          {item.label}
        </span>
      </NavLink>
    )

    if (sidebarCollapsed) {
      return (
        <Tooltip key={item.path} content={item.label} position="right" delay={100}>
          {navLink}
        </Tooltip>
      )
    }
    return <React.Fragment key={item.path}>{navLink}</React.Fragment>
  }

  return (
    <aside
      className={cn(
        'relative flex flex-col h-full bg-white dark:bg-surface-950 border-r border-neutral-200 dark:border-surface-800',
        'transition-all duration-300 ease-smooth',
        sidebarCollapsed ? 'w-16' : 'w-56',
        className
      )}
    >
      <nav className="flex-1 p-3 space-y-1 overflow-y-auto scrollbar-thin">
        {mainNavItems.map(renderNavItem)}
      </nav>

      <div className="p-3 space-y-1 border-t border-neutral-200 dark:border-surface-800">
        {bottomNavItems.map(renderNavItem)}
      </div>

      <button
        onClick={toggleSidebarCollapsed}
        className={cn(
          'absolute -right-3 top-1/2 -translate-y-1/2 z-10',
          'h-6 w-6 rounded-full bg-white dark:bg-surface-900',
          'border border-neutral-200 dark:border-surface-700',
          'flex items-center justify-center',
          'text-neutral-500 hover:text-neutral-700 dark:text-neutral-400 dark:hover:text-neutral-200',
          'shadow-soft hover:shadow-md dark:shadow-none dark:hover:shadow-none transition-all duration-200'
        )}
      >
        {sidebarCollapsed ? (
          <ChevronRight className="h-3.5 w-3.5" />
        ) : (
          <ChevronLeft className="h-3.5 w-3.5" />
        )}
      </button>
    </aside>
  )
}

export { Sidebar }
