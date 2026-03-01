import { useEffect, useMemo } from 'react'
import { useNavigate } from 'react-router-dom'
import { ProjectStatus } from '@madnis-media/shared'
import { Card, CardBody, CardFooter, CardHeader } from '../components/ui/Card'
import { Button } from '../components/ui/Button'
import { Badge } from '../components/ui/Badge'
import { Spinner } from '../components/ui/Spinner'
import { useProjectStore } from '../stores/projectStore'

function getBadgeVariant(status: ProjectStatus): 'default' | 'success' | 'info' {
  if (status === ProjectStatus.COMPLETED) return 'success'
  if (status === ProjectStatus.ACTIVE) return 'info'
  return 'default'
}

export function VideosPage() {
  const navigate = useNavigate()
  const { projects, isLoading, fetchProjects } = useProjectStore()

  useEffect(() => {
    fetchProjects()
  }, [fetchProjects])

  const sortedProjects = useMemo(
    () => [...projects].sort((a, b) => new Date(b.updated_at).getTime() - new Date(a.updated_at).getTime()),
    [projects]
  )

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold text-surface-900 dark:text-surface-100">Videos</h1>
          <p className="text-sm text-surface-500 dark:text-surface-400">All your projects and generated outputs.</p>
        </div>
        <Button onClick={() => navigate('/project/new')}>New Project</Button>
      </div>

      {isLoading ? (
        <div className="flex h-40 items-center justify-center rounded-2xl border border-surface-200 bg-white dark:border-surface-800 dark:bg-surface-900">
          <Spinner size="lg" />
        </div>
      ) : sortedProjects.length === 0 ? (
        <Card>
          <CardBody className="py-8 text-center">
            <p className="text-surface-700 dark:text-surface-200">No videos yet.</p>
            <p className="mt-1 text-sm text-surface-500 dark:text-surface-400">Create your first project to generate videos.</p>
            <Button className="mt-4" onClick={() => navigate('/project/new')}>Create project</Button>
          </CardBody>
        </Card>
      ) : (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          {sortedProjects.map((project) => (
            <Card key={project.id} hover>
              <CardHeader
                title={project.name}
                subtitle={project.description || 'No description provided'}
                action={<Badge variant={getBadgeVariant(project.status)}>{project.status}</Badge>}
              />
              <CardBody>
                <p className="text-xs text-surface-500 dark:text-surface-400">
                  Updated {new Date(project.updated_at).toLocaleString()}
                </p>
              </CardBody>
              <CardFooter>
                <Button variant="outline" size="sm" onClick={() => navigate(`/project/${project.id}`)}>
                  Open Chat
                </Button>
                <Button size="sm" onClick={() => navigate(`/project/${project.id}/dashboard`)}>
                  Open Dashboard
                </Button>
              </CardFooter>
            </Card>
          ))}
        </div>
      )}
    </div>
  )
}
