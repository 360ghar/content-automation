import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { cn } from '../../lib/utils'
import { Badge } from '../ui/Badge'
import { Project, ProjectStatus } from '@madnis-media/shared'

interface ProjectCardProps {
  project: Project
  onDelete: (id: string) => void
  onDuplicate: (project: Project) => void
}

function getStatusBadge(status: ProjectStatus) {
  switch (status) {
    case ProjectStatus.ACTIVE:
      return { label: 'In Progress', variant: 'info' as const, dot: true }
    case ProjectStatus.COMPLETED:
      return { label: 'Completed', variant: 'success' as const, dot: false }
    case ProjectStatus.DRAFT:
      return { label: 'Draft', variant: 'warning' as const, dot: false }
    case ProjectStatus.ARCHIVED:
      return { label: 'Archived', variant: 'default' as const, dot: false }
    default:
      return { label: 'Unknown', variant: 'default' as const, dot: false }
  }
}

function getRelativeTime(dateString: string): string {
  const date = new Date(dateString)
  const now = new Date()
  const diffMs = now.getTime() - date.getTime()
  const diffMins = Math.floor(diffMs / 60000)
  const diffHours = Math.floor(diffMs / 3600000)
  const diffDays = Math.floor(diffMs / 86400000)

  if (diffMins < 1) return 'Just now'
  if (diffMins < 60) return `${diffMins}m ago`
  if (diffHours < 24) return `${diffHours}h ago`
  if (diffDays < 7) return `${diffDays}d ago`
  return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' })
}

export function ProjectCard({ project, onDelete, onDuplicate }: ProjectCardProps) {
  const navigate = useNavigate()
  const [isHovered, setIsHovered] = useState(false)
  const statusBadge = getStatusBadge(project.status)

  const handleClick = () => {
    navigate(`/project/${project.id}`)
  }

  const handleContinue = (e: React.MouseEvent) => {
    e.stopPropagation()
    navigate(`/project/${project.id}`)
  }

  const handleDuplicate = (e: React.MouseEvent) => {
    e.stopPropagation()
    onDuplicate(project)
  }

  const handleDelete = (e: React.MouseEvent) => {
    e.stopPropagation()
    onDelete(project.id)
  }

  return (
    <div
      onClick={handleClick}
      onMouseEnter={() => setIsHovered(true)}
      onMouseLeave={() => setIsHovered(false)}
      className={cn(
        'group relative rounded-2xl border border-surface-200 dark:border-surface-800',
        'bg-white dark:bg-surface-900 overflow-hidden cursor-pointer',
        'transition-all duration-300 ease-smooth',
        'hover:shadow-soft-lg hover:border-primary-300 dark:hover:border-primary-700',
        'hover:scale-[1.02]'
      )}
      role="button"
      tabIndex={0}
    >
      <div className="aspect-video bg-gradient-to-br from-surface-100 to-surface-200 dark:from-surface-800 dark:to-surface-700 relative overflow-hidden">
        <div className="absolute inset-0 flex items-center justify-center">
          <div className="w-16 h-16 rounded-full bg-surface-300/50 dark:bg-surface-600/50 flex items-center justify-center">
            <svg className="w-8 h-8 text-surface-500 dark:text-surface-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M15 10l4.553-2.276A1 1 0 0121 8.618v6.764a1 1 0 01-1.447.894L15 14M5 18h8a2 2 0 002-2V8a2 2 0 00-2-2H5a2 2 0 00-2 2v8a2 2 0 002 2z" />
            </svg>
          </div>
        </div>
        
        <div
          className={cn(
            'absolute inset-0 bg-black/60 dark:bg-black/70 flex items-center justify-center gap-2',
            'transition-opacity duration-200',
            isHovered ? 'opacity-100' : 'opacity-0'
          )}
        >
          <button
            onClick={handleContinue}
            className="px-3 py-1.5 bg-white dark:bg-surface-800 text-surface-900 dark:text-surface-100 rounded-lg text-sm font-medium hover:bg-surface-100 dark:hover:bg-surface-700 transition-colors"
          >
            {project.status === ProjectStatus.COMPLETED ? 'View' : 'Continue'}
          </button>
          <button
            onClick={handleDuplicate}
            className="px-3 py-1.5 bg-white/20 dark:bg-surface-700/50 text-white dark:text-surface-100 rounded-lg text-sm font-medium hover:bg-white/30 dark:hover:bg-surface-700/70 transition-colors"
          >
            Duplicate
          </button>
          <button
            onClick={handleDelete}
            className="px-3 py-1.5 bg-error-500/80 dark:bg-error-600/90 text-white dark:text-surface-100 rounded-lg text-sm font-medium hover:bg-error-600 dark:hover:bg-error-700 transition-colors"
          >
            Delete
          </button>
        </div>
      </div>

      <div className="p-4">
        <div className="flex items-start justify-between gap-2 mb-2">
          <h3 className="font-semibold text-surface-900 dark:text-surface-100 truncate flex-1">
            {project.name}
          </h3>
          <Badge variant={statusBadge.variant} dot={statusBadge.dot} size="sm">
            {statusBadge.label}
          </Badge>
        </div>
        
        {project.description && (
          <p className="text-sm text-surface-500 dark:text-surface-400 line-clamp-2 mb-2">
            {project.description}
          </p>
        )}
        
        <p className="text-xs text-surface-400 dark:text-surface-500">
          Updated {getRelativeTime(project.updated_at)}
        </p>
      </div>
    </div>
  )
}