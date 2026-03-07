import React from 'react'
import { Badge } from '../ui/Badge'
import { Card } from '../ui/Card'
import { ProgressBar } from '../ui/ProgressBar'
import type { LivePacket, PhaseDetails } from './types'
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  FileText,
  Image,
  Loader2,
  Music2,
  Sparkles,
  Video,
} from 'lucide-react'

interface TimelineViewProps {
  phases: PhaseDetails[]
  livePacket?: LivePacket
  selectedArtifactId?: string | null
  onArtifactClick?: (artifactId: string) => void
}

const PHASE_ICONS: Record<string, React.ReactNode> = {
  ideation: <Sparkles className="h-5 w-5" />,
  script_generation: <FileText className="h-5 w-5" />,
  asset_generation: <Image className="h-5 w-5" />,
  shot_prompt_building: <FileText className="h-5 w-5" />,
  frame_generation: <Image className="h-5 w-5" />,
  video_generation: <Video className="h-5 w-5" />,
  audio_production: <Music2 className="h-5 w-5" />,
  assembly_export: <Sparkles className="h-5 w-5" />,
}

const PHASE_LABELS: Record<string, string> = {
  ideation: 'Ideation',
  script_generation: 'Script Generation',
  asset_generation: 'Asset Generation',
  shot_prompt_building: 'Shot Prompt Building',
  frame_generation: 'Frame Generation',
  video_generation: 'Video Generation',
  audio_production: 'Audio Production',
  assembly_export: 'Assembly & Export',
}

const STATUS_VARIANTS: Record<string, 'default' | 'success' | 'warning' | 'error' | 'info'> = {
  completed: 'success',
  complete: 'success',
  in_progress: 'info',
  generating: 'info',
  running: 'info',
  checkpoint: 'warning',
  failed: 'error',
}

function getPhaseDisplayStatus(
  phase: PhaseDetails,
  livePacket: LivePacket | undefined,
  index: number
): string {
  if (phase.error) return 'failed'

  const currentPhase = livePacket?.currentPhase
  if (phase.status === 'completed') return 'completed'
  if (currentPhase === phase.phase) return 'in_progress'

  if (currentPhase) {
    const phaseIndex = {
      ideation: 0,
      script_generation: 1,
      asset_generation: 2,
      shot_prompt_building: 3,
      frame_generation: 4,
      video_generation: 5,
      audio_production: 6,
      assembly_export: 7,
    }[currentPhase]
    if (phaseIndex !== undefined && index < phaseIndex) {
      return 'completed'
    }
  }

  return phase.status
}

function getPhaseProgress(phase: PhaseDetails, livePacket: LivePacket | undefined, status: string): number {
  if (status === 'completed') return 100
  if (status === 'failed') return 100

  const liveItems = (livePacket?.liveGenerations || []).filter((item) => item.phase === phase.phase)
  if (liveItems.length > 0) {
    return Math.max(...liveItems.map((item) => Number(item.progress || 0)))
  }

  return status === 'in_progress' ? 12 : 0
}

export const TimelineView: React.FC<TimelineViewProps> = ({
  phases,
  livePacket,
  selectedArtifactId,
  onArtifactClick,
}) => {
  return (
    <div className="space-y-4">
      {phases.map((phase, index) => {
        const status = getPhaseDisplayStatus(phase, livePacket, index)
        const progress = getPhaseProgress(phase, livePacket, status)
        const liveItems = (livePacket?.liveGenerations || [])
          .filter((item) => item.phase === phase.phase)
          .sort((left, right) =>
            String(right.updatedAt || right.startedAt || '').localeCompare(
              String(left.updatedAt || left.startedAt || '')
            )
          )
        const activeItem = liveItems[0]
        const phaseArtifacts = (livePacket?.artifacts || [])
          .filter((artifact) => artifact.phase === phase.phase)
          .slice(0, 4)

        return (
          <Card key={phase.phase} className="overflow-hidden p-0">
            <div className="border-b border-surface-200 px-5 py-4 dark:border-surface-800">
              <div className="flex items-start justify-between gap-4">
                <div className="flex items-start gap-3">
                  <div className={`mt-0.5 flex h-11 w-11 items-center justify-center rounded-2xl ${
                    status === 'completed'
                      ? 'bg-success-50 text-success-600 dark:bg-success-950/40 dark:text-success-400'
                      : status === 'failed'
                        ? 'bg-error-50 text-error-600 dark:bg-error-950/40 dark:text-error-400'
                        : status === 'in_progress'
                          ? 'bg-primary-50 text-primary-600 dark:bg-primary-950/40 dark:text-primary-400'
                          : 'bg-surface-100 text-surface-500 dark:bg-surface-800 dark:text-surface-400'
                  }`}>
                    {status === 'completed' ? <CheckCircle2 className="h-5 w-5" /> : status === 'in_progress' ? <Loader2 className="h-5 w-5 animate-spin" /> : PHASE_ICONS[phase.phase] || <Sparkles className="h-5 w-5" />}
                  </div>
                  <div>
                    <div className="text-base font-semibold text-surface-900 dark:text-surface-100">
                      {PHASE_LABELS[phase.phase] || phase.phase}
                    </div>
                    <div className="mt-1 flex flex-wrap items-center gap-3 text-sm text-surface-500 dark:text-surface-400">
                      <Badge variant={STATUS_VARIANTS[status] || 'default'}>{status}</Badge>
                      {phase.startedAt && (
                        <span className="inline-flex items-center gap-1">
                          <Clock className="h-3.5 w-3.5" />
                          {new Date(phase.startedAt).toLocaleString()}
                        </span>
                      )}
                      {phase.durationSeconds ? <span>{Math.round(phase.durationSeconds)}s</span> : null}
                    </div>
                  </div>
                </div>
              </div>
            </div>

            <div className="space-y-4 px-5 py-4">
              <ProgressBar
                value={progress}
                max={100}
                showValue
                variant={status === 'failed' ? 'error' : status === 'completed' ? 'success' : 'primary'}
              />

              {activeItem && (
                <div className="rounded-2xl bg-surface-50 p-4 dark:bg-surface-950">
                  <div className="text-xs uppercase tracking-wide text-surface-500 dark:text-surface-400">
                    Currently Generating
                  </div>
                  <div className="mt-1 text-sm font-medium text-surface-800 dark:text-surface-200">
                    {activeItem.itemName || activeItem.label}
                  </div>
                  {(activeItem.streamText || activeItem.promptText) && (
                    <div className="mt-2 text-sm text-surface-600 dark:text-surface-400">
                      {activeItem.streamText || activeItem.promptText}
                    </div>
                  )}
                </div>
              )}

              {phaseArtifacts.length > 0 && (
                <div className="space-y-2">
                  <div className="text-xs uppercase tracking-wide text-surface-500 dark:text-surface-400">
                    Artifacts
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {phaseArtifacts.map((artifact) => (
                      <button
                        key={artifact.id}
                        type="button"
                        onClick={() => onArtifactClick?.(artifact.id)}
                        className={`max-w-full rounded-full border px-3 py-1.5 text-left text-sm transition-colors ${
                          selectedArtifactId === artifact.id
                            ? 'border-primary-500 bg-primary-50 text-primary-700 dark:bg-primary-950/40 dark:text-primary-300'
                            : 'border-surface-200 bg-white text-surface-600 hover:border-surface-300 hover:text-surface-900 dark:border-surface-700 dark:bg-surface-900 dark:text-surface-400 dark:hover:border-surface-600 dark:hover:text-surface-200'
                        }`}
                      >
                        <span className="block truncate font-medium">{artifact.title}</span>
                        {(artifact.previewText || artifact.fullText) && (
                          <span className="mt-0.5 block truncate text-xs opacity-80">
                            {artifact.previewText || artifact.fullText}
                          </span>
                        )}
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {phase.error && (
                <div className="flex items-start gap-2 rounded-2xl border border-error-200 bg-error-50 p-4 text-sm text-error-700 dark:border-error-900 dark:bg-error-950/30 dark:text-error-300">
                  <AlertTriangle className="mt-0.5 h-4 w-4 flex-shrink-0" />
                  {phase.error}
                </div>
              )}
            </div>
          </Card>
        )
      })}
    </div>
  )
}

export default TimelineView
