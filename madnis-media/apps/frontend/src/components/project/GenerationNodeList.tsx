import React from 'react'
import {
  AlertTriangle,
  AudioLines,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Clapperboard,
  Image as ImageIcon,
  Layers3,
  MessageSquareText,
  PlayCircle,
  Radar,
  Sparkles,
  Wand2,
} from 'lucide-react'

import type { ArtifactInspectorSelection } from '../pipeline/types'
import { Badge } from '../ui/Badge'
import { Button } from '../ui/Button'
import { Card } from '../ui/Card'
import { ErrorBoundary } from '../ui/ErrorBoundary'
import { ProgressBar } from '../ui/ProgressBar'
import { cn, formatTime } from '../../lib/utils'
import type {
  GenerationWorkspaceNode,
  GenerationWorkspaceStage,
} from '@/features/workspace/model/types'

/* ------------------------------------------------------------------ */
/*  Variant / icon helpers                                             */
/* ------------------------------------------------------------------ */

function stageVariant(status: GenerationWorkspaceStage['status']) {
  if (status === 'active') return 'info'
  if (status === 'checkpoint') return 'warning'
  if (status === 'complete') return 'success'
  return 'default'
}

function nodeVariant(status: GenerationWorkspaceNode['status']) {
  if (status === 'live') return 'info'
  if (status === 'warning') return 'warning'
  if (status === 'failed') return 'error'
  if (status === 'complete') return 'success'
  return 'default'
}

function stageIcon(stageId: GenerationWorkspaceStage['id']) {
  switch (stageId) {
    case 'scripts':
      return <Sparkles className="h-4 w-4" />
    case 'prompts':
      return <Wand2 className="h-4 w-4" />
    case 'images':
      return <ImageIcon className="h-4 w-4" />
    case 'videos':
      return <Clapperboard className="h-4 w-4" />
    case 'audio':
      return <AudioLines className="h-4 w-4" />
    case 'assembly':
      return <Layers3 className="h-4 w-4" />
  }
}

function nodeIcon(kind: GenerationWorkspaceNode['kind']) {
  switch (kind) {
    case 'brief':
      return <Sparkles className="h-4 w-4" />
    case 'clarification':
      return <AlertTriangle className="h-4 w-4" />
    case 'prompt':
      return <Wand2 className="h-4 w-4" />
    case 'asset':
      return <ImageIcon className="h-4 w-4" />
    case 'shot':
      return <PlayCircle className="h-4 w-4" />
    case 'checkpoint':
      return <CheckCircle2 className="h-4 w-4" />
    case 'activity':
      return <Radar className="h-4 w-4" />
    default:
      return <MessageSquareText className="h-4 w-4" />
  }
}

function nodeKindLabel(kind: GenerationWorkspaceNode['kind']) {
  switch (kind) {
    case 'brief':
      return 'Brief'
    case 'clarification':
      return 'Clarification'
    case 'prompt':
      return 'Prompt'
    case 'asset':
      return 'Artifact'
    case 'shot':
      return 'Shot'
    case 'checkpoint':
      return 'Checkpoint'
    case 'activity':
      return 'Trace'
    default:
      return 'Stream'
  }
}

function isMediaUrl(url?: string) {
  return Boolean(url && /\.(png|jpe?g|webp|gif|mp4|webm|mov|mp3|wav|m4a|aac|ogg)$/i.test(url))
}

function previewForNode(node: GenerationWorkspaceNode) {
  const url = node.thumbnailUrl || node.mediaUrl
  if (!url || !isMediaUrl(url)) {
    return null
  }

  if (/\.(mp4|webm|mov)$/i.test(url)) {
    return <video src={url} controls className="aspect-video w-full rounded-2xl bg-black/80 object-cover" />
  }

  if (/\.(mp3|wav|m4a|aac|ogg)$/i.test(url)) {
    return <audio src={url} controls className="w-full" />
  }

  return <img src={url} alt={node.title} className="aspect-video w-full rounded-2xl object-cover" />
}

/* ------------------------------------------------------------------ */
/*  StageRail                                                          */
/* ------------------------------------------------------------------ */

export interface StageRailProps {
  stages: GenerationWorkspaceStage[]
  activeNodeId: string | null
  onStageToggle: (stageId: GenerationWorkspaceStage['id']) => void
}

export const StageRail: React.FC<StageRailProps> = ({
  stages,
  activeNodeId,
  onStageToggle,
}) => {
  return (
    <Card className="overflow-hidden border-surface-200/80 bg-white/80 shadow-[0_24px_60px_-40px_rgba(15,23,42,0.45)] backdrop-blur dark:border-surface-800 dark:bg-surface-950/70">
      <div className="border-b border-surface-200 px-4 py-4 dark:border-surface-800">
        <div className="text-xs uppercase tracking-[0.24em] text-surface-500 dark:text-surface-400">
          Generation Map
        </div>
        <div className="mt-2 text-lg font-semibold text-surface-900 dark:text-surface-100">
          Stage Flow
        </div>
      </div>
      <div className="space-y-2 p-3">
        {stages.map((stage) => {
          const isActiveStage = stage.nodes.some((node) => node.id === activeNodeId)
          return (
            <button
              key={stage.id}
              type="button"
              onClick={() => onStageToggle(stage.id)}
              className={cn(
                'w-full rounded-2xl border px-3 py-3 text-left transition-all',
                isActiveStage
                  ? 'border-primary-400 bg-primary-50/80 shadow-sm dark:border-primary-500/50 dark:bg-primary-950/30'
                  : 'border-surface-200 bg-white hover:border-surface-300 dark:border-surface-800 dark:bg-surface-950/60 dark:hover:border-surface-700'
              )}
            >
              <div className="flex items-start gap-3">
                <div className="mt-0.5 flex h-9 w-9 items-center justify-center rounded-2xl bg-surface-100 text-surface-600 dark:bg-surface-900 dark:text-surface-300">
                  {stageIcon(stage.id)}
                </div>
                <div className="min-w-0 flex-1">
                  <div className="flex items-center justify-between gap-2">
                    <div className="truncate text-sm font-semibold text-surface-900 dark:text-surface-100">
                      {stage.label}
                    </div>
                    <Badge variant={stageVariant(stage.status)}>{stage.status}</Badge>
                  </div>
                  <div className="mt-1 text-xs text-surface-500 dark:text-surface-400">
                    {stage.summary}
                  </div>
                  <div className="mt-2">
                    <ProgressBar value={stage.progress} />
                  </div>
                </div>
              </div>
            </button>
          )
        })}
      </div>
    </Card>
  )
}

/* ------------------------------------------------------------------ */
/*  ExecutionNodeCard                                                   */
/* ------------------------------------------------------------------ */

interface ExecutionNodeCardProps {
  node: GenerationWorkspaceNode
  isActive: boolean
  showTrace: boolean
  onSelect?: (selection: ArtifactInspectorSelection) => void
  onApproveCheckpoint?: () => void
  onRequestCheckpointChanges?: () => void
}

function ExecutionNodeCard({
  node,
  isActive,
  showTrace,
  onSelect,
  onApproveCheckpoint,
  onRequestCheckpointChanges,
}: ExecutionNodeCardProps) {
  if (!showTrace && node.visibility === 'debug') {
    return null
  }

  const preview = previewForNode(node)

  return (
    <div
      className={cn(
        'rounded-[1.6rem] border p-4 transition-all',
        isActive
          ? 'border-primary-400 bg-primary-50/70 shadow-[0_18px_40px_-28px_rgba(59,130,246,0.65)] dark:border-primary-500/50 dark:bg-primary-950/25'
          : 'border-surface-200 bg-white/90 dark:border-surface-800 dark:bg-surface-950/75'
      )}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <span className="rounded-full bg-surface-100 p-2 text-surface-600 dark:bg-surface-900 dark:text-surface-300">
              {nodeIcon(node.kind)}
            </span>
            <div className="min-w-0">
              <div className="truncate text-sm font-semibold text-surface-900 dark:text-surface-100">
                {node.title}
              </div>
              <div className="mt-0.5 text-xs text-surface-500 dark:text-surface-400">
                {formatTime(node.timestamp)}
              </div>
            </div>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant={nodeVariant(node.status)}>{node.status}</Badge>
          <Badge variant="default">{nodeKindLabel(node.kind)}</Badge>
        </div>
      </div>

      {node.summary && (
        <div className="mt-3 whitespace-pre-wrap text-sm leading-6 text-surface-700 dark:text-surface-300">
          {node.summary}
        </div>
      )}

      {preview && <div className="mt-4 overflow-hidden rounded-2xl">{preview}</div>}

      <div className="mt-4 flex flex-wrap items-center gap-2">
        {node.selection && (
          <Button
            size="sm"
            variant={isActive ? 'primary' : 'ghost'}
            onClick={() => onSelect?.(node.selection!)}
          >
            Inspect
          </Button>
        )}
        {node.kind === 'checkpoint' && (
          <>
            <Button size="sm" variant="primary" onClick={onApproveCheckpoint}>
              Approve
            </Button>
            <Button size="sm" variant="secondary" onClick={onRequestCheckpointChanges}>
              Request Changes
            </Button>
          </>
        )}
      </div>
    </div>
  )
}

/* ------------------------------------------------------------------ */
/*  StageSection                                                       */
/* ------------------------------------------------------------------ */

export interface StageSectionProps {
  stage: GenerationWorkspaceStage
  activeNodeId: string | null
  open: boolean
  showTrace: boolean
  onToggle: () => void
  onSelect?: (selection: ArtifactInspectorSelection) => void
  onApproveCheckpoint?: () => void
  onRequestCheckpointChanges?: () => void
}

export const StageSection: React.FC<StageSectionProps> = ({
  stage,
  activeNodeId,
  open,
  showTrace,
  onToggle,
  onSelect,
  onApproveCheckpoint,
  onRequestCheckpointChanges,
}) => {
  const visibleNodes = showTrace
    ? stage.nodes
    : stage.nodes.filter((node) => node.visibility === 'default')
  const stageHasContent = visibleNodes.length > 0

  return (
    <Card className="overflow-hidden border-surface-200/80 bg-white/85 shadow-[0_24px_60px_-42px_rgba(15,23,42,0.45)] backdrop-blur dark:border-surface-800 dark:bg-surface-950/70">
      <button
        type="button"
        onClick={onToggle}
        className="flex w-full items-start justify-between gap-4 border-b border-surface-200 px-5 py-4 text-left dark:border-surface-800"
      >
        <div className="min-w-0">
          <div className="flex items-center gap-3">
            <span className="rounded-2xl bg-surface-100 p-2 text-surface-600 dark:bg-surface-900 dark:text-surface-300">
              {stageIcon(stage.id)}
            </span>
            <div>
              <div className="text-base font-semibold text-surface-900 dark:text-surface-100">
                {stage.label}
              </div>
              <div className="mt-1 text-sm text-surface-500 dark:text-surface-400">
                {stage.description}
              </div>
            </div>
          </div>
          <div className="mt-4 flex flex-wrap items-center gap-2">
            <Badge variant={stageVariant(stage.status)}>{stage.status}</Badge>
            <span className="text-xs text-surface-500 dark:text-surface-400">
              {stage.summary}
            </span>
          </div>
        </div>
        <div className="flex items-center gap-3">
          <div className="w-28">
            <ProgressBar value={stage.progress} />
          </div>
          {open ? <ChevronDown className="h-4 w-4" /> : <ChevronRight className="h-4 w-4" />}
        </div>
      </button>

      {open && (
        <div className="space-y-4 p-5">
          {!stageHasContent && (
            <div className="rounded-[1.4rem] border border-dashed border-surface-300 bg-surface-50 px-4 py-5 text-sm text-surface-500 dark:border-surface-700 dark:bg-surface-900/60 dark:text-surface-400">
              Waiting for this stage to start.
            </div>
          )}

          {visibleNodes.map((node) => (
            <ExecutionNodeCard
              key={node.id}
              node={node}
              isActive={node.id === activeNodeId}
              showTrace={showTrace}
              onSelect={onSelect}
              onApproveCheckpoint={onApproveCheckpoint}
              onRequestCheckpointChanges={onRequestCheckpointChanges}
            />
          ))}
        </div>
      )}
    </Card>
  )
}

/* ------------------------------------------------------------------ */
/*  GenerationNodeList  (composition of StageRail + StageSection list) */
/* ------------------------------------------------------------------ */

export interface GenerationNodeListProps {
  stages: GenerationWorkspaceStage[]
  activeNodeId: string | null
  showTrace: boolean
  collapsedStages: Record<string, boolean>
  onToggleStage: (stageId: GenerationWorkspaceStage['id']) => void
  onSelectInspectorItem: (selection: ArtifactInspectorSelection) => void
  onApproveCheckpoint?: () => void
  onRequestCheckpointChanges?: () => void
}

export const GenerationNodeList: React.FC<GenerationNodeListProps> = ({
  stages,
  activeNodeId,
  showTrace,
  collapsedStages,
  onToggleStage,
  onSelectInspectorItem,
  onApproveCheckpoint,
  onRequestCheckpointChanges,
}) => {
  return (
    <ErrorBoundary fallback={<div className="p-4 text-center text-surface-500">Failed to render pipeline stages.</div>}>
      <div className="space-y-5">
        {stages.map((stage) => {
          const isOpen = !(collapsedStages[stage.id] ?? stage.defaultCollapsed)
          return (
            <ErrorBoundary key={stage.id}>
              <StageSection
                stage={stage}
                activeNodeId={activeNodeId}
                open={isOpen}
                showTrace={showTrace}
                onToggle={() => onToggleStage(stage.id)}
                onSelect={onSelectInspectorItem}
                onApproveCheckpoint={onApproveCheckpoint}
                onRequestCheckpointChanges={onRequestCheckpointChanges}
              />
            </ErrorBoundary>
          )
        })}
      </div>
    </ErrorBoundary>
  )
}

export default GenerationNodeList
