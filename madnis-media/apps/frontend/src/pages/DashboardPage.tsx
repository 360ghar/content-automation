import { useState, useCallback } from 'react'
import { useNavigate } from 'react-router-dom'
import { useQueryClient } from '@tanstack/react-query'
import { useProjects, useUsageStats, useDeleteProject } from '../hooks'
import { projectKeys } from '../hooks/useProjects'
import { Tabs } from '../components/ui/Tabs'
import { ProjectStatus } from '@madnis-media/shared'
import { projectService } from '../services/projectService'
import type { Project } from '../types'
import {
  HeroSection,
  ProjectGrid,
  StorageInfo,
  NewProjectModal,
} from '../components/dashboard'
import { mergeProjectIntoCachedList } from './projectCreationState'

const filterTabs = [
  { value: 'all', label: 'All' },
  { value: ProjectStatus.ACTIVE, label: 'In Progress' },
  { value: ProjectStatus.COMPLETED, label: 'Completed' },
]

export function DashboardPage() {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const { data: projects = [], isLoading } = useProjects()
  const { data: usageStats } = useUsageStats()
  const deleteProjectMutation = useDeleteProject()
  const [isModalOpen, setIsModalOpen] = useState(false)
  const [statusFilter, setStatusFilter] = useState<ProjectStatus | null>(null)
  const [searchQuery, setSearchQuery] = useState('')

  const filteredProjects = projects.filter((project) => {
    const matchesStatus = !statusFilter || project.status === statusFilter
    const matchesSearch = !searchQuery ||
      project.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
      (project.description?.toLowerCase().includes(searchQuery.toLowerCase()) ?? false)
    return matchesStatus && matchesSearch
  })

  const handleNewProject = () => {
    setIsModalOpen(true)
  }

  const handleDeleteProject = useCallback(
    async (id: string) => {
      if (window.confirm('Are you sure you want to delete this project?')) {
        try {
          await deleteProjectMutation.mutateAsync(id)
        } catch (error) {
          console.error('Failed to delete project:', error)
        }
      }
    },
    [deleteProjectMutation]
  )

  const handleDuplicateProject = useCallback(
    async (project: { id: string }) => {
      try {
        const newProject = await projectService.duplicateProject(project.id)
        queryClient.setQueryData<Project[]>(projectKeys.lists(), (existingProjects) =>
          mergeProjectIntoCachedList(existingProjects, newProject)
        )
        queryClient.setQueryData(projectKeys.detail(newProject.id), newProject)
        navigate(`/project/${newProject.id}`)
      } catch (error) {
        console.error('Failed to duplicate project:', error)
      }
    },
    [navigate, queryClient]
  )

  const handleTabChange = (value: string) => {
    setStatusFilter(value === 'all' ? null : (value as ProjectStatus))
  }

  const handleSearch = (query: string) => {
    setSearchQuery(query)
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
            <div className="mb-4">
              <input
                type="text"
                placeholder="Search projects..."
                value={searchQuery}
                onChange={(e) => handleSearch(e.target.value)}
                className="px-4 py-2 border border-surface-300 dark:border-surface-700 rounded-lg bg-white dark:bg-surface-800 text-surface-900 dark:text-surface-100"
              />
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
