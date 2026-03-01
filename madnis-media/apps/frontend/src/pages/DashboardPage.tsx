import { useEffect, useState, useCallback } from 'react'
import { useNavigate } from 'react-router-dom'
import { useProjectStore } from '../stores/projectStore'
import { useBillingStore } from '../stores/billingStore'
import { Tabs } from '../components/ui/Tabs'
import { ProjectStatus } from '@madnis-media/shared'
import {
  HeroSection,
  ProjectGrid,
  StorageInfo,
  NewProjectModal,
} from '../components/dashboard'

const filterTabs = [
  { value: 'all', label: 'All' },
  { value: ProjectStatus.ACTIVE, label: 'In Progress' },
  { value: ProjectStatus.COMPLETED, label: 'Completed' },
]

export function DashboardPage() {
  const navigate = useNavigate()
  const {
    projects,
    isLoading,
    fetchProjects,
    deleteProject,
    createProject,
    getFilteredProjects,
    statusFilter,
    setStatusFilter,
  } = useProjectStore()
  const { usageStats, fetchUsageStats } = useBillingStore()
  const [isModalOpen, setIsModalOpen] = useState(false)

  useEffect(() => {
    fetchProjects()
    fetchUsageStats()
  }, [fetchProjects, fetchUsageStats])

  const filteredProjects = getFilteredProjects()

  const handleNewProject = () => {
    setIsModalOpen(true)
  }

  const handleDeleteProject = useCallback(
    async (id: string) => {
      if (window.confirm('Are you sure you want to delete this project?')) {
        try {
          await deleteProject(id)
        } catch (error) {
          console.error('Failed to delete project:', error)
        }
      }
    },
    [deleteProject]
  )

  const handleDuplicateProject = useCallback(
    async (project: { name: string; description: string | null }) => {
      try {
        const newProject = await createProject({
          name: `${project.name} (Copy)`,
          description: project.description || undefined,
        })
        navigate(`/project/${newProject.id}`)
      } catch (error) {
        console.error('Failed to duplicate project:', error)
      }
    },
    [createProject, navigate]
  )

  const handleTabChange = (value: string) => {
    setStatusFilter(value === 'all' ? null : (value as ProjectStatus))
  }

  return (
    <div className="min-h-screen bg-surface-50 dark:bg-surface-950">
      <main className="max-w-7xl mx-auto px-6 py-8">
        <HeroSection onNewProject={handleNewProject} hasProjects={projects.length > 0} />

        {projects.length > 0 && (
          <div className="mt-8">
            <div className="flex items-center justify-between mb-6">
              <h2 className="text-xl font-semibold text-surface-900 dark:text-surface-100">
                Your Projects
              </h2>
              <Tabs
                items={filterTabs}
                value={statusFilter || 'all'}
                onChange={handleTabChange}
                variant="pills"
              >
                <div />
              </Tabs>
            </div>

            <ProjectGrid
              projects={filteredProjects}
              isLoading={isLoading}
              onDeleteProject={handleDeleteProject}
              onDuplicateProject={handleDuplicateProject}
              onNewProject={handleNewProject}
            />
          </div>
        )}

        <div className="mt-8">
          <StorageInfo
            usedBytes={usageStats?.storage_used_bytes ?? 0}
            totalBytes={usageStats?.storage_limit_bytes ?? 0}
            monthlyCost={(usageStats?.monthly_spend ?? 0) / 100}
          />
        </div>
      </main>

      <NewProjectModal open={isModalOpen} onClose={() => setIsModalOpen(false)} />
    </div>
  )
}