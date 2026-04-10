import React from 'react'
import { Card } from '@/components/ui/Card'
import { Badge } from '@/components/ui/Badge'
import { Button } from '@/components/ui/Button'
import { ProgressBar } from '@/components/ui/ProgressBar'
import { PhaseTimeline } from '@/components/pipeline'
import { CurrentlyGenerating } from '@/components/pipeline'
import { QuickStats } from '@/components/pipeline'
import { ReferencePreview } from '@/components/pipeline'
import { ChevronLeft, ChevronRight } from 'lucide-react'
import type { ActivityEvent, Asset, Phase, Shot } from '@/features/pipeline/model/types'
import { cn } from '@/lib/utils'

interface ProjectSidebarProps {
  collapsed: boolean
  onToggle: () => void
  phases: Phase[]
  currentPhaseIndex: number
  progress: number
  estimatedTimeRemaining: number
  totalCost: number
  elapsedTime: number
  completedShots: number
  totalShots: number
  currentlyGenerating: Shot[]
  generatingProgress: number
  characters: Asset[]
  locations: Asset[]
  activityLog: ActivityEvent[]
  onPhaseClick?: (phase: Phase) => void
}

export const ProjectSidebar: React.FC<ProjectSidebarProps> = ({
  collapsed,
  onToggle,
  phases,
  currentPhaseIndex,
  progress,
  estimatedTimeRemaining,
  totalCost,
  elapsedTime,
  completedShots,
  totalShots,
  currentlyGenerating,
  generatingProgress,
  characters,
  locations,
  activityLog,
  onPhaseClick,
}) => {
  if (collapsed) {
    return (
      <div className="w-12 flex-shrink-0 bg-white dark:bg-dark-surface border-l border-surface-200 dark:border-surface-800 flex flex-col items-center py-4">
        <Button
          variant="ghost"
          size="sm"
          onClick={onToggle}
          className="h-8 w-8 p-0"
        >
          <ChevronLeft className="h-4 w-4" />
        </Button>
        <div className="mt-4 flex flex-col items-center gap-2">
          <div className="w-2 h-2 rounded-full bg-primary-500" />
          <div className="writing-mode-vertical text-xs text-surface-500 dark:text-surface-400 transform rotate-180" style={{ writingMode: 'vertical-rl' }}>
            {Math.round(progress)}%
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className={cn(
      "flex-shrink-0 bg-white dark:bg-dark-surface border-l border-surface-200 dark:border-surface-800 overflow-hidden transition-all duration-300",
      "w-[320px] xl:w-[360px]"
    )}>
      <div className="h-full flex flex-col">
        <div className="flex items-center justify-between px-4 py-3 border-b border-surface-200 dark:border-surface-800">
          <h2 className="text-sm font-semibold text-surface-700 dark:text-surface-300">Pipeline Status</h2>
          <Button
            variant="ghost"
            size="sm"
            onClick={onToggle}
            className="h-8 w-8 p-0"
          >
            <ChevronRight className="h-4 w-4" />
          </Button>
        </div>

        <div className="flex-1 overflow-y-auto p-4 space-y-4">
          <Card className="p-3">
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-medium text-surface-500 dark:text-surface-400">Progress</span>
              <Badge variant="info" size="sm">{Math.round(progress)}%</Badge>
            </div>
            <ProgressBar value={progress} size="sm" />
          </Card>

          <Card className="p-3">
            <h3 className="text-xs font-semibold text-surface-500 dark:text-surface-400 uppercase tracking-wide mb-3">Phases</h3>
            <PhaseTimeline
              phases={phases}
              currentPhase={currentPhaseIndex}
              onPhaseClick={onPhaseClick}
              compact
            />
          </Card>

          <QuickStats
            duration={elapsedTime}
            shotsComplete={completedShots}
            shotsTotal={totalShots}
            cost={totalCost}
            eta={estimatedTimeRemaining}
          />

          {currentlyGenerating.length > 0 && (
            <CurrentlyGenerating
              shot={currentlyGenerating[0]}
              progress={generatingProgress}
              estimatedTimeRemaining={estimatedTimeRemaining}
            />
          )}

          {(characters.length > 0 || locations.length > 0) && (
            <Card className="p-3">
              <h3 className="text-xs font-semibold text-surface-500 dark:text-surface-400 uppercase tracking-wide mb-3">References</h3>
              <ReferencePreview
                characters={characters}
                locations={locations}
                onAssetClick={() => undefined}
                compact
              />
            </Card>
          )}

          {activityLog.length > 0 && (
            <Card className="p-3">
              <h3 className="text-xs font-semibold text-surface-500 dark:text-surface-400 uppercase tracking-wide mb-3">Recent Activity</h3>
              <div className="space-y-2 max-h-48 overflow-y-auto">
                {activityLog.slice(0, 5).map((event) => (
                  <div key={event.id} className="flex items-start gap-2">
                    <div className={cn(
                      "w-1.5 h-1.5 rounded-full mt-1.5 flex-shrink-0",
                      event.status === 'error' ? 'bg-error-500' :
                      event.status === 'success' ? 'bg-success-500' : 'bg-surface-400'
                    )} />
                    <div className="min-w-0">
                      <p className="text-xs text-surface-700 dark:text-surface-300 truncate">{event.message}</p>
                      <p className="text-[10px] text-surface-400 dark:text-surface-500">
                        {event.timestamp.toLocaleTimeString()}
                      </p>
                    </div>
                  </div>
                ))}
              </div>
            </Card>
          )}
        </div>
      </div>
    </div>
  )
}
