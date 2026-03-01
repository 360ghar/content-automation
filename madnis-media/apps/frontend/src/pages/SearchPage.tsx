import { useEffect, useMemo } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { Card, CardBody } from '../components/ui/Card'
import { Button } from '../components/ui/Button'
import { Spinner } from '../components/ui/Spinner'
import { useProjectStore } from '../stores/projectStore'

export function SearchPage() {
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const { projects, isLoading, fetchProjects } = useProjectStore()
  const query = (searchParams.get('q') || '').trim().toLowerCase()

  useEffect(() => {
    fetchProjects()
  }, [fetchProjects])

  const results = useMemo(() => {
    if (!query) return []
    return projects.filter((project) => {
      const name = project.name.toLowerCase()
      const description = (project.description || '').toLowerCase()
      return name.includes(query) || description.includes(query)
    })
  }, [projects, query])

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-surface-900 dark:text-surface-100">Search</h1>
        <p className="text-sm text-surface-500 dark:text-surface-400">
          {query ? `Results for "${query}"` : 'Type a search term in the header to find projects.'}
        </p>
      </div>

      {isLoading ? (
        <div className="flex h-40 items-center justify-center rounded-2xl border border-surface-200 bg-white dark:border-surface-800 dark:bg-surface-900">
          <Spinner size="lg" />
        </div>
      ) : !query ? (
        <Card>
          <CardBody className="py-8 text-center text-surface-600 dark:text-surface-300">
            Enter a search query to view matching projects.
          </CardBody>
        </Card>
      ) : results.length === 0 ? (
        <Card>
          <CardBody className="space-y-3 py-8 text-center">
            <p className="text-surface-700 dark:text-surface-200">No matching projects found.</p>
            <Button size="sm" onClick={() => navigate('/dashboard')}>Go to dashboard</Button>
          </CardBody>
        </Card>
      ) : (
        <div className="space-y-3">
          {results.map((project) => (
            <Card key={project.id} hover clickable onClick={() => navigate(`/project/${project.id}`)}>
              <CardBody className="flex items-center justify-between gap-3">
                <div>
                  <p className="font-medium text-surface-900 dark:text-surface-100">{project.name}</p>
                  <p className="text-sm text-surface-500 dark:text-surface-400">{project.description || 'No description provided'}</p>
                </div>
                <Button size="sm" variant="outline" onClick={() => navigate(`/project/${project.id}`)}>
                  Open
                </Button>
              </CardBody>
            </Card>
          ))}
        </div>
      )}
    </div>
  )
}
