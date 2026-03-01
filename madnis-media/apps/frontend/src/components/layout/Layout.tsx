import React from 'react'
import { cn } from '../../lib/utils'
import { Header } from './Header'
import { Sidebar } from './Sidebar'

interface LayoutProps {
  children: React.ReactNode
  showSidebar?: boolean
  fullWidth?: boolean
}

const Layout: React.FC<LayoutProps> = ({ children, showSidebar = true, fullWidth = false }) => {
  return (
    <div className="min-h-screen bg-neutral-50 dark:bg-dark-bg">
      <Header />
      <div className="flex">
        {showSidebar && (
          <Sidebar
            className={cn(
              'sticky top-16 h-[calc(100vh-4rem)]'
            )}
          />
        )}
        <main
          className={cn(
            'flex-1 min-h-[calc(100vh-4rem)]',
            'transition-all duration-300',
            !fullWidth && 'px-4 py-6 md:px-6 lg:px-8'
          )}
        >
          <div className={fullWidth ? 'h-full' : 'max-w-7xl mx-auto'}>
            {children}
          </div>
        </main>
      </div>
    </div>
  )
}

export { Layout }
