import { Project } from '@madnis-media/shared'
import { ProjectCard } from './ProjectCard'
import { Skeleton } from '../ui/Skeleton'
import { EmptyState } from './EmptyState'

interface ProjectGridProps {
  projects: Project[]
  isLoading: boolean
  onDeleteProject: (id: string) => void
  onDuplicateProject: (project: Project) => void
  onNewProject: () => void
}

function ProjectCardSkeleton() {
  return (
    <div className="rounded-2xl border border-surface-200 dark:border-surface-800 bg-white dark:bg-surface-900 overflow-hidden">
      <div className="aspect-video bg-surface-100 dark:bg-surface-800 relative overflow-hidden">
        <Skeleton variant="rectangular" className="absolute inset-0" />
      </div>
      <div className="p-4 space-y-3">
        <div className="flex items-start justify-between gap-2">
          <Skeleton variant="text" width="60%" height={20} />
          <Skeleton variant="rectangular" width={70} height={24} className="rounded-full" />
        </div>
        <Skeleton variant="text" width="100%" height={14} />
        <Skeleton variant="text" width="40%" height={12} />
      </div>
    </div>
  )
}

export function ProjectGrid({
  projects,
  isLoading,
  onDeleteProject,
  onDuplicateProject,
  onNewProject,
}: ProjectGridProps) {
  if (isLoading) {
    return (
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-6">
        {Array.from({ length: 8 }).map((_, i) => (
          <ProjectCardSkeleton key={i} />
        ))}
      </div>
    )
  }

  if (projects.length === 0) {
    return <EmptyState onCreateFirst={onNewProject} />
  }

  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-6">
      {projects.map((project) => (
        <ProjectCard
          key={project.id}
          project={project}
          onDelete={onDeleteProject}
          onDuplicate={onDuplicateProject}
        />
      ))}
    </div>
  )
}