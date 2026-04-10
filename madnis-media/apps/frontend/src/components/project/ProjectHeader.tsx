import React, { useState } from 'react'
import { Badge } from '@/components/ui/Badge'
import { Button } from '@/components/ui/Button'
import { ProgressBar } from '@/components/ui/ProgressBar'
import { ModeSwitcher, type ProjectMode } from './ModeSwitcher'
import { Pencil, Check, X, Download, Share2, Pause, Play } from 'lucide-react'
import type { PipelinePhase } from '@/types'
import { PipelinePhase as PP, PipelineStatus } from '@madnis-media/shared'

interface ProjectHeaderProps {
  projectName: string
  currentPhase: PipelinePhase | null
  pipelineStatus: PipelineStatus | null
  progress: number
  totalCost: number
  elapsedTime: number
  isPaused: boolean
  mode: ProjectMode
  onModeChange: (mode: ProjectMode) => void
  onEditTitle: (name: string) => Promise<void>
  onExport: () => void
  onShare: () => void
  onPauseResume: () => void
  isUpdatingPipelineState?: boolean
  isExporting?: boolean
  showModeSwitcher?: boolean
  showControls?: boolean
}

const PHASE_LABELS: Record<PipelinePhase, string> = {
  [PP.IDEATION]: 'Ideation',
  [PP.SCRIPT_GENERATION]: 'Script',
  [PP.ASSET_GENERATION]: 'Assets',
  [PP.SHOT_PROMPT_BUILDING]: 'Shot Prompts',
  [PP.FRAME_GENERATION]: 'Frames',
  [PP.VIDEO_GENERATION]: 'Video',
  [PP.AUDIO_PRODUCTION]: 'Audio',
  [PP.ASSEMBLY_EXPORT]: 'Export',
}

function getPhaseBadgeLabel(status: PipelineStatus | null, phaseName: string | null): string {
  if (status === PipelineStatus.PAUSED) return 'Paused'
  if (status === PipelineStatus.FAILED) return 'Failed'
  if (status === PipelineStatus.PENDING) return 'Pending'
  return phaseName || 'Starting'
}

export const ProjectHeader: React.FC<ProjectHeaderProps> = ({
  projectName,
  currentPhase,
  pipelineStatus,
  progress,
  totalCost,
  elapsedTime,
  isPaused,
  mode,
  onModeChange,
  onEditTitle,
  onExport,
  onShare,
  onPauseResume,
  isUpdatingPipelineState = false,
  isExporting = false,
  showModeSwitcher = true,
  showControls = true,
}) => {
  const [isEditingTitle, setIsEditingTitle] = useState(false)
  const [editedTitle, setEditedTitle] = useState(projectName)

  const handleSaveTitle = async () => {
    if (editedTitle.trim() === '') return
    await onEditTitle(editedTitle.trim())
    setIsEditingTitle(false)
  }

  const handleCancelEdit = () => {
    setEditedTitle(projectName)
    setIsEditingTitle(false)
  }

  const phaseLabel = currentPhase ? PHASE_LABELS[currentPhase] : null
  const badgeLabel = getPhaseBadgeLabel(pipelineStatus, phaseLabel)
  const isFailed = pipelineStatus === PipelineStatus.FAILED

  const formatTime = (seconds: number) => {
    const mins = Math.floor(seconds / 60)
    if (mins >= 60) {
      const hrs = Math.floor(mins / 60)
      const remainMins = mins % 60
      return `${hrs}h ${remainMins}m`
    }
    return `${mins}m`
  }

  return (
    <header className="shrink-0 bg-white dark:bg-dark-surface border-b border-surface-200 dark:border-surface-800">
      <div className="px-4 py-2.5 flex items-center justify-between gap-4">
        <div className="flex items-center gap-3 min-w-0">
          {isEditingTitle ? (
            <div className="flex items-center gap-2">
              <input
                type="text"
                value={editedTitle}
                onChange={(e) => setEditedTitle(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') handleSaveTitle()
                  if (e.key === 'Escape') handleCancelEdit()
                }}
                className="h-8 px-2 text-sm font-medium bg-surface-50 dark:bg-surface-800 border border-surface-300 dark:border-surface-600 rounded-md focus:outline-none focus:ring-2 focus:ring-primary-500"
                autoFocus
              />
              <Button
                variant="ghost"
                size="sm"
                onClick={handleSaveTitle}
                className="h-8 w-8 p-0 text-success-600"
              >
                <Check className="h-4 w-4" />
              </Button>
              <Button
                variant="ghost"
                size="sm"
                onClick={handleCancelEdit}
                className="h-8 w-8 p-0 text-surface-500"
              >
                <X className="h-4 w-4" />
              </Button>
            </div>
          ) : (
            <div className="flex items-center gap-2 group">
              <h1 className="text-base font-semibold text-surface-900 dark:text-surface-100 truncate">
                {projectName || 'New Project'}
              </h1>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => setIsEditingTitle(true)}
                className="h-6 w-6 p-0 opacity-0 group-hover:opacity-100 transition-opacity"
              >
                <Pencil className="h-3 w-3" />
              </Button>
            </div>
          )}
        </div>

        <div className="flex items-center gap-3 flex-shrink-0">
          {currentPhase && (
            <Badge variant={isFailed ? 'error' : 'info'} size="md" dot>
              {badgeLabel}
            </Badge>
          )}

          <div className="hidden md:flex items-center gap-2 min-w-[120px]">
            <ProgressBar value={progress} size="sm" showValue />
          </div>

          <div className="hidden lg:flex items-center gap-4 text-sm">
            <div className="flex items-center gap-1.5">
              <span className="text-surface-500 dark:text-surface-400">$</span>
              <span className="font-medium text-surface-700 dark:text-surface-300">{totalCost.toFixed(2)}</span>
            </div>
            <div className="flex items-center gap-1.5">
              <span className="text-surface-500 dark:text-surface-400">{formatTime(elapsedTime)}</span>
            </div>
          </div>

          {showControls && (
            <div className="hidden sm:flex items-center gap-2">
              <Button
                variant="ghost"
                size="sm"
                onClick={onPauseResume}
                disabled={isUpdatingPipelineState}
                className="h-8"
              >
                {isPaused ? (
                  <>
                    <Play className="h-4 w-4 mr-1" />
                    Resume
                  </>
                ) : (
                  <>
                    <Pause className="h-4 w-4 mr-1" />
                    Pause
                  </>
                )}
              </Button>

              <Button
                variant="ghost"
                size="sm"
                onClick={onExport}
                disabled={isExporting}
                className="h-8"
              >
                <Download className="h-4 w-4 mr-1" />
                {isExporting ? 'Exporting...' : 'Export'}
              </Button>

              <Button
                variant="ghost"
                size="sm"
                onClick={onShare}
                className="h-8 w-8 p-0"
              >
                <Share2 className="h-4 w-4" />
              </Button>
            </div>
          )}

          {showModeSwitcher && <ModeSwitcher value={mode} onChange={onModeChange} />}
        </div>
      </div>
    </header>
  )
}
