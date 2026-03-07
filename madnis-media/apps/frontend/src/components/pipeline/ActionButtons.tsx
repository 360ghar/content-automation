import React from 'react'
import { cn } from '../../lib/utils'
import { Button } from '../ui/Button'

interface ActionButtonsProps {
  isPaused: boolean
  onPause: () => void
  onResume: () => void
  onOpenProjectWorkspace: () => void
  onReturnToChat: () => void
  primaryActionDisabled?: boolean
  primaryActionLabel?: string
  primaryActionLoading?: boolean
  workspaceLabel?: string
  className?: string
}

const ActionButtons: React.FC<ActionButtonsProps> = ({
  isPaused,
  onPause,
  onResume,
  onOpenProjectWorkspace,
  onReturnToChat,
  primaryActionDisabled = false,
  primaryActionLabel,
  primaryActionLoading = false,
  workspaceLabel = 'View Project Details',
  className,
}) => {
  return (
    <div className={cn('flex flex-col gap-2', className)}>
      <Button
        variant={isPaused ? 'primary' : 'secondary'}
        size="md"
        fullWidth
        disabled={primaryActionDisabled}
        loading={primaryActionLoading}
        onClick={isPaused ? onResume : onPause}
        leftIcon={
          isPaused ? (
            <svg className="w-4 h-4" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zM9.555 7.168A1 1 0 008 8v4a1 1 0 001.555.832l3-2a1 1 0 000-1.664l-3-2z" clipRule="evenodd" />
            </svg>
          ) : (
            <svg className="w-4 h-4" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M18 10a8 8 0 11-16 0 8 8 0 0116 0zM7 8a1 1 0 012 0v4a1 1 0 11-2 0V8zm5-1a1 1 0 00-1 1v4a1 1 0 102 0V8a1 1 0 00-1-1z" clipRule="evenodd" />
            </svg>
          )
        }
      >
        {primaryActionLabel || (isPaused ? 'Resume Pipeline' : 'Pause Pipeline')}
      </Button>

      <Button
        variant="outline"
        size="md"
        fullWidth
        onClick={onOpenProjectWorkspace}
        leftIcon={
          <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-8l-4-4m0 0L8 8m4-4v12" />
          </svg>
        }
      >
        {workspaceLabel}
      </Button>

      <Button
        variant="ghost"
        size="md"
        fullWidth
        onClick={onReturnToChat}
        leftIcon={
          <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8 12h.01M12 12h.01M16 12h.01M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 01-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z" />
          </svg>
        }
      >
        Return to Chat
      </Button>
    </div>
  )
}

export { ActionButtons }
