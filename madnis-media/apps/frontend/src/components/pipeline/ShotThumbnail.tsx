import React from 'react'
import { cn } from '../../lib/utils'
import { Shot, ShotStatus } from './types'
import { Badge } from '../ui/Badge'
import { Tooltip } from '../ui/Tooltip'

const statusConfig: Record<ShotStatus, { icon: React.ReactNode; variant: 'success' | 'warning' | 'error' | 'info' | 'default'; label: string }> = {
  complete: {
    icon: <svg className="w-3 h-3" fill="currentColor" viewBox="0 0 20 20"><path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" /></svg>,
    variant: 'success',
    label: 'Complete'
  },
  generating: {
    icon: <div className="w-2 h-2 rounded-full bg-current animate-pulse" />,
    variant: 'info',
    label: 'Generating'
  },
  pending: {
    icon: <div className="w-2 h-2 rounded-full bg-current" />,
    variant: 'default',
    label: 'Pending'
  },
  warning: {
    icon: <svg className="w-3 h-3" fill="currentColor" viewBox="0 0 20 20"><path fillRule="evenodd" d="M8.257 3.099c.765-1.36 2.722-1.36 3.486 0l5.58 9.92c.75 1.334-.213 2.98-1.742 2.98H4.42c-1.53 0-2.493-1.646-1.743-2.98l5.58-9.92zM11 13a1 1 0 11-2 0 1 1 0 012 0zm-1-8a1 1 0 00-1 1v3a1 1 0 002 0V6a1 1 0 00-1-1z" clipRule="evenodd" /></svg>,
    variant: 'warning',
    label: 'Warning'
  },
  failed: {
    icon: <svg className="w-3 h-3" fill="currentColor" viewBox="0 0 20 20"><path fillRule="evenodd" d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z" clipRule="evenodd" /></svg>,
    variant: 'error',
    label: 'Failed'
  }
}

interface ShotThumbnailProps {
  shot: Shot
  onClick?: () => void
  className?: string
}

const ShotThumbnail: React.FC<ShotThumbnailProps> = ({ shot, onClick, className }) => {
  const config = statusConfig[shot.status]

  return (
    <Tooltip
      content={
        <div className="text-center">
          <div className="font-medium">Shot {shot.number}</div>
          <div className="text-xs opacity-75">{config.label}</div>
          {shot.duration && <div className="text-xs opacity-75">{shot.duration}s</div>}
        </div>
      }
      position="top"
    >
      <button
        onClick={onClick}
        className={cn(
          'relative aspect-video rounded-lg overflow-hidden group',
          'border-2 transition-all duration-200',
          'focus:outline-none focus:ring-2 focus:ring-primary-500',
          shot.status === 'complete' && 'border-success-300 hover:border-success-400',
          shot.status === 'generating' && 'border-primary-300 hover:border-primary-400',
          shot.status === 'pending' && 'border-surface-200 dark:border-surface-700 hover:border-surface-300 dark:hover:border-surface-600',
          shot.status === 'warning' && 'border-warning-300 hover:border-warning-400',
          shot.status === 'failed' && 'border-error-300 hover:border-error-400',
          className
        )}
      >
        {shot.thumbnail ? (
          <img
            src={shot.thumbnail}
            alt={`Shot ${shot.number}`}
            className="w-full h-full object-cover"
          />
        ) : (
          <div className="w-full h-full bg-surface-100 dark:bg-surface-800 flex items-center justify-center">
            <span className="text-xs font-medium text-surface-400 dark:text-surface-500">#{shot.number}</span>
          </div>
        )}

        <div className="absolute inset-0 bg-gradient-to-t from-black/60 via-transparent to-transparent opacity-0 group-hover:opacity-100 transition-opacity duration-200" />

        <div className="absolute top-1 left-1">
          <span className="text-[10px] font-bold text-white bg-black/50 px-1.5 py-0.5 rounded">
            #{shot.number}
          </span>
        </div>

        <div className="absolute bottom-1 left-1 right-1 flex items-center justify-between">
          <Badge variant={config.variant} size="sm" className="text-[9px] px-1 py-0">
            {config.icon}
          </Badge>
          {shot.duration && (
            <span className="text-[9px] font-medium text-white bg-black/50 px-1 rounded">
              {shot.duration}s
            </span>
          )}
        </div>

        {shot.status === 'generating' && (
          <div className="absolute inset-0 bg-primary-500/20 animate-pulse" />
        )}
      </button>
    </Tooltip>
  )
}

export { ShotThumbnail }
