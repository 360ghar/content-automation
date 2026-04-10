import React, { useState } from 'react'

import { ChatMessage } from '../chat/ChatMessage'
import { Badge } from '../ui/Badge'
import { Button } from '../ui/Button'
import { Card, CardBody, CardHeader } from '../ui/Card'
import { ProgressBar } from '../ui/ProgressBar'
import { usePromptDetails } from '@/features/pipeline/hooks/useProjectDetails'
import { formatTime } from '../../lib/utils'
import type { ArtifactInspectorSelection } from '../pipeline/types'
import type {
  ProjectWorkspaceMode,
  WorkspacePromptEntry,
  WorkspaceTimelineEntry,
} from '@/features/workspace/model/types'

interface WorkspaceTimelineProps {
  projectId?: string
  entries: WorkspaceTimelineEntry[]
  isLoading?: boolean
  onRegenerateMessage?: (messageId: string) => void
  onSendSuggestion?: (content: string) => void
  onOpenInspector?: (selection: ArtifactInspectorSelection) => void
  onChangeMode?: (mode: ProjectWorkspaceMode) => void
  onApproveCheckpoint?: () => void
  onRequestCheckpointChanges?: () => void
}

function mediaType(url?: string | null, mimeType?: string | null): 'image' | 'video' | 'audio' | 'unknown' {
  const value = `${mimeType || ''} ${url || ''}`.toLowerCase()
  if (value.includes('audio') || value.endsWith('.mp3') || value.endsWith('.wav')) {
    return 'audio'
  }
  if (value.includes('video') || value.endsWith('.mp4') || value.endsWith('.webm')) {
    return 'video'
  }
  if (value.includes('image') || value.endsWith('.jpg') || value.endsWith('.jpeg') || value.endsWith('.png') || value.endsWith('.webp')) {
    return 'image'
  }
  return 'unknown'
}

function SummaryDetails({
  title,
  children,
}: {
  title: string
  children: React.ReactNode
}) {
  return (
    <details className="rounded-xl border border-surface-200 bg-surface-50 px-3 py-2 dark:border-surface-800 dark:bg-surface-900/60">
      <summary className="cursor-pointer text-sm font-medium text-surface-700 dark:text-surface-200">
        {title}
      </summary>
      <div className="mt-3 text-sm text-surface-600 dark:text-surface-300">{children}</div>
    </details>
  )
}

function MediaPreview({
  url,
  mimeType,
  title,
}: {
  url?: string | null
  mimeType?: string | null
  title: string
}) {
  const type = mediaType(url, mimeType)

  if (!url) {
    return (
      <div className="flex aspect-video items-center justify-center rounded-2xl bg-surface-100 text-sm text-surface-500 dark:bg-surface-800 dark:text-surface-400">
        Preview pending
      </div>
    )
  }

  if (type === 'video') {
    return <video src={url} controls className="aspect-video w-full rounded-2xl bg-black/80 object-cover" />
  }

  if (type === 'audio') {
    return (
      <div className="rounded-2xl border border-surface-200 bg-surface-50 p-4 dark:border-surface-800 dark:bg-surface-900/60">
        <div className="mb-3 text-sm font-medium text-surface-700 dark:text-surface-200">{title}</div>
        <audio src={url} controls className="w-full" />
      </div>
    )
  }

  return <img src={url} alt={title} className="aspect-video w-full rounded-2xl object-cover" />
}

function PromptCard({
  projectId,
  entry,
}: {
  projectId?: string
  entry: WorkspacePromptEntry
}) {
  const [expanded, setExpanded] = useState(false)
  const promptDetails = usePromptDetails(projectId, expanded ? entry.prompt.id : undefined)
  const promptScope = entry.prompt.entityType || entry.prompt.promptType || 'generation'
  const displayReferences =
    expanded && promptDetails.data
      ? promptDetails.data.current.assetReferences
      : entry.prompt.references

  return (
    <Card>
      <CardHeader
        title="Prompt"
        subtitle={`${entry.prompt.phase || 'generation'} · ${formatTime(entry.timestamp)}`}
        action={
          <div className="flex items-center gap-2">
            <Badge variant="default">{promptScope}</Badge>
            <Badge variant={entry.prompt.editable ? 'info' : 'default'}>
              {entry.prompt.editable ? 'Editable' : 'Locked'}
            </Badge>
          </div>
        }
      />
      <CardBody className="space-y-3">
        <Button
          variant="ghost"
          size="sm"
          onClick={() => setExpanded((current) => !current)}
          className="px-0"
        >
          {expanded ? 'Hide lineage' : 'Show lineage'}
        </Button>
        <SummaryDetails title="Positive Prompt">
          <div className="whitespace-pre-wrap">{entry.prompt.text}</div>
        </SummaryDetails>
        <SummaryDetails title="Negative Prompt">
          <div className="whitespace-pre-wrap">{entry.prompt.negativePrompt || 'None'}</div>
        </SummaryDetails>
        <SummaryDetails title="Parameters">
          <pre className="whitespace-pre-wrap rounded-xl bg-surface-950 p-3 text-xs text-surface-100">
            {JSON.stringify(entry.prompt.generationParams || {}, null, 2)}
          </pre>
        </SummaryDetails>
        <SummaryDetails title="References">
          <pre className="whitespace-pre-wrap rounded-xl bg-surface-950 p-3 text-xs text-surface-100">
            {JSON.stringify(displayReferences || {}, null, 2)}
          </pre>
        </SummaryDetails>
        {expanded && promptDetails.data && (
          <>
            <SummaryDetails title={`Versions (${promptDetails.data.versions.length})`}>
              <div className="space-y-3">
                {promptDetails.data.versions.map((version) => (
                  <div key={`${entry.id}:version:${version.versionNumber}`} className="rounded-xl border border-surface-200 p-3 dark:border-surface-800">
                    <div className="mb-1 text-xs uppercase tracking-wide text-surface-400">
                      Version {version.versionNumber}
                    </div>
                    <div className="whitespace-pre-wrap text-sm text-surface-700 dark:text-surface-200">
                      {version.promptText}
                    </div>
                    {version.negativePrompt && (
                      <div className="mt-2 text-xs text-surface-500 dark:text-surface-400">
                        Negative: {version.negativePrompt}
                      </div>
                    )}
                    {Object.keys(version.generationParams || {}).length > 0 && (
                      <pre className="mt-3 whitespace-pre-wrap rounded-xl bg-surface-950 p-3 text-xs text-surface-100">
                        {JSON.stringify(version.generationParams, null, 2)}
                      </pre>
                    )}
                    {(
                      Array.isArray(version.referencesUsed)
                        ? version.referencesUsed.length > 0
                        : Object.keys(version.referencesUsed || {}).length > 0
                    ) && (
                      <pre className="mt-3 whitespace-pre-wrap rounded-xl bg-surface-950 p-3 text-xs text-surface-100">
                        {JSON.stringify(version.referencesUsed, null, 2)}
                      </pre>
                    )}
                    {(version.changeReason || version.userFeedback) && (
                      <div className="mt-3 space-y-1 text-xs text-surface-500 dark:text-surface-400">
                        {version.changeReason && <div>Reason: {version.changeReason}</div>}
                        {version.userFeedback && <div>Feedback: {version.userFeedback}</div>}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </SummaryDetails>
            <SummaryDetails title={`Generated Assets (${promptDetails.data.generatedAssets.length})`}>
              <div className="grid grid-cols-2 gap-3">
                {promptDetails.data.generatedAssets.map((asset) => (
                  <div key={`${entry.id}:asset:${asset.id}`} className="rounded-xl border border-surface-200 p-3 dark:border-surface-800">
                    {asset.thumbnail ? (
                      <img src={asset.thumbnail} alt={asset.name} className="mb-2 aspect-video w-full rounded-lg object-cover" />
                    ) : (
                      <div className="mb-2 flex aspect-video items-center justify-center rounded-lg bg-surface-100 text-xs text-surface-500 dark:bg-surface-900/60 dark:text-surface-400">
                        Preview pending
                      </div>
                    )}
                    <div className="text-sm font-medium text-surface-700 dark:text-surface-200">
                      {asset.name}
                    </div>
                    <div className="text-xs text-surface-500 dark:text-surface-400">
                      {asset.status}
                    </div>
                  </div>
                ))}
              </div>
            </SummaryDetails>
          </>
        )}
      </CardBody>
    </Card>
  )
}

export const WorkspaceTimeline: React.FC<WorkspaceTimelineProps> = ({
  projectId,
  entries,
  isLoading = false,
  onRegenerateMessage,
  onSendSuggestion,
  onOpenInspector,
  onChangeMode,
  onApproveCheckpoint,
  onRequestCheckpointChanges,
}) => {
  if (isLoading && entries.length === 0) {
    return (
      <div className="flex h-full items-center justify-center text-sm text-surface-500 dark:text-surface-400">
        Loading workspace…
      </div>
    )
  }

  if (entries.length === 0) {
    return (
      <div className="flex h-full items-center justify-center text-center text-surface-500 dark:text-surface-400">
        <div>
          <p className="text-lg font-medium">Start the conversation</p>
          <p className="mt-1 text-sm">Describe your video idea to begin</p>
        </div>
      </div>
    )
  }

  return (
    <div className="space-y-4">
      {entries.map((entry) => {
        if (entry.type === 'chat_message') {
          return (
            <div key={entry.id} className="group">
              <ChatMessage
                message={entry.message}
                showTimestamp
                onRegenerate={
                  onRegenerateMessage
                    ? () => onRegenerateMessage(entry.message.id)
                    : undefined
                }
              />
            </div>
          )
        }

        if (entry.type === 'clarification_card') {
          return (
            <Card key={entry.id} className="border-primary-200 dark:border-primary-900/60">
              <CardHeader
                title="Clarifications Needed"
                subtitle={`Assistant · ${formatTime(entry.timestamp)}`}
                action={<Badge variant="info">Reply in chat</Badge>}
              />
              <CardBody className="space-y-3">
                {entry.questions.map((question, index) => (
                  <div key={`${entry.id}:${index}`} className="rounded-2xl bg-surface-50 p-4 dark:bg-surface-900/60">
                    <div className="text-sm font-medium text-surface-800 dark:text-surface-100">
                      {question.question}
                    </div>
                    {question.options.length > 0 && (
                      <div className="mt-3 flex flex-wrap gap-2">
                        {question.options.map((option) => (
                          <Button
                            key={`${entry.id}:${question.question}:${option.label}`}
                            variant="secondary"
                            size="sm"
                            onClick={() =>
                              onSendSuggestion?.(`For "${question.question}": ${option.label}`)
                            }
                          >
                            {option.label}
                          </Button>
                        ))}
                      </div>
                    )}
                  </div>
                ))}
              </CardBody>
            </Card>
          )
        }

        if (entry.type === 'brief_card') {
          return (
            <Card key={entry.id}>
              <CardHeader
                title={entry.brief.title || 'Creative Brief'}
                subtitle={`Brief ready · ${formatTime(entry.timestamp)}`}
                action={<Badge variant="success">Ready</Badge>}
              />
              <CardBody className="space-y-3">
                <p className="text-sm text-surface-700 dark:text-surface-200">{entry.brief.logline}</p>
                <SummaryDetails title="Brief Details">
                  <div className="space-y-3">
                    <div>
                      <div className="text-xs uppercase tracking-wide text-surface-400">Setting</div>
                      <div>{entry.brief.setting || 'Pending'}</div>
                    </div>
                    <div>
                      <div className="text-xs uppercase tracking-wide text-surface-400">Visual Tone</div>
                      <div>{entry.brief.visualTone || 'Pending'}</div>
                    </div>
                    <div>
                      <div className="text-xs uppercase tracking-wide text-surface-400">Technical Specs</div>
                      <pre className="mt-1 whitespace-pre-wrap rounded-xl bg-surface-950 p-3 text-xs text-surface-100">
                        {JSON.stringify(entry.brief.technicalSpecs || {}, null, 2)}
                      </pre>
                    </div>
                  </div>
                </SummaryDetails>
                <div className="flex gap-2">
                  <Button variant="primary" size="sm" onClick={() => onChangeMode?.('review')}>
                    Open Review
                  </Button>
                  <Button variant="ghost" size="sm" onClick={() => onChangeMode?.('monitor')}>
                    Open Monitor
                  </Button>
                </div>
              </CardBody>
            </Card>
          )
        }

        if (entry.type === 'streaming_artifact') {
          return (
            <Card key={entry.id}>
              <CardHeader
                title={entry.artifact.title}
                subtitle={`${entry.artifact.phase.replace(/_/g, ' ')} · ${formatTime(entry.timestamp)}`}
                action={
                  <Badge variant={entry.artifact.status === 'complete' ? 'success' : 'info'}>
                    {entry.artifact.status}
                  </Badge>
                }
              />
              <CardBody className="space-y-3">
                {(entry.artifact.url || entry.artifact.thumbnailUrl) && (
                  <MediaPreview
                    url={entry.artifact.url || entry.artifact.thumbnailUrl}
                    mimeType={entry.artifact.mimeType}
                    title={entry.artifact.title}
                  />
                )}
                {entry.artifact.previewText && (
                  <div className="rounded-2xl bg-surface-50 p-4 text-sm text-surface-700 dark:bg-surface-900/60 dark:text-surface-200">
                    {entry.artifact.previewText}
                  </div>
                )}
                <div className="flex gap-2">
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() => onOpenInspector?.({ type: 'artifact', id: entry.artifact.id })}
                  >
                    Inspect
                  </Button>
                </div>
              </CardBody>
            </Card>
          )
        }

        if (entry.type === 'prompt_card') {
          return <PromptCard key={entry.id} projectId={projectId} entry={entry} />
        }

        if (entry.type === 'asset_card') {
          return (
            <Card key={entry.id}>
              <CardHeader
                title={entry.asset.name || entry.asset.type}
                subtitle={`${entry.asset.type.replace(/_/g, ' ')} · ${formatTime(entry.timestamp)}`}
                action={
                  <Badge variant={entry.asset.status === 'complete' ? 'success' : 'info'}>
                    {entry.asset.status}
                  </Badge>
                }
              />
              <CardBody className="space-y-3">
                <MediaPreview
                  url={entry.asset.fileUrl || entry.asset.thumbnail}
                  title={entry.asset.name || entry.asset.type}
                />
                <div className="flex flex-wrap gap-2">
                  {typeof entry.asset.qcResult?.score === 'number' && (
                    <Badge variant="info">QC {Math.round(entry.asset.qcResult.score)}</Badge>
                  )}
                  {entry.asset.characterId && <Badge variant="default">Character</Badge>}
                  {entry.asset.locationId && <Badge variant="default">Location</Badge>}
                </div>
                <SummaryDetails title="Prompt">
                  <div className="space-y-2">
                    <div className="whitespace-pre-wrap">{entry.asset.prompt.positive}</div>
                    {entry.asset.prompt.negative && (
                      <div className="text-surface-500 dark:text-surface-400">
                        Negative: {entry.asset.prompt.negative}
                      </div>
                    )}
                  </div>
                </SummaryDetails>
                <div className="flex gap-2">
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() => onOpenInspector?.({ type: 'asset', id: entry.asset.id })}
                  >
                    Inspect
                  </Button>
                </div>
              </CardBody>
            </Card>
          )
        }

        if (entry.type === 'shot_card') {
          return (
            <Card key={entry.id}>
              <CardHeader
                title={`Shot ${entry.shot.number}`}
                subtitle={`${entry.shot.shotType.replace(/_/g, ' ')} · ${formatTime(entry.timestamp)}`}
                action={
                  <Badge variant={entry.shot.status === 'complete' ? 'success' : 'info'}>
                    {entry.shot.status}
                  </Badge>
                }
              />
              <CardBody className="space-y-3">
                <MediaPreview
                  url={
                    entry.shot.videoAsset?.fileUrl ||
                    entry.shot.frameAsset?.fileUrl ||
                    entry.shot.frameAsset?.thumbnail
                  }
                  title={`Shot ${entry.shot.number}`}
                />
                {entry.shot.actionDescription && (
                  <p className="text-sm text-surface-700 dark:text-surface-200">
                    {entry.shot.actionDescription}
                  </p>
                )}
                <SummaryDetails title="Shot Prompt">
                  <div className="space-y-2">
                    <div className="whitespace-pre-wrap">{entry.shot.prompt.text}</div>
                    {entry.shot.prompt.negative && (
                      <div className="text-surface-500 dark:text-surface-400">
                        Negative: {entry.shot.prompt.negative}
                      </div>
                    )}
                  </div>
                </SummaryDetails>
                {entry.shot.continuityNotes.length > 0 && (
                  <SummaryDetails title="Continuity Notes">
                    <ul className="space-y-1">
                      {entry.shot.continuityNotes.map((note) => (
                        <li key={`${entry.id}:${note}`}>{note}</li>
                      ))}
                    </ul>
                  </SummaryDetails>
                )}
                <div className="flex gap-2">
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() => onOpenInspector?.({ type: 'shot', id: entry.shot.id })}
                  >
                    Inspect
                  </Button>
                </div>
              </CardBody>
            </Card>
          )
        }

        if (entry.type === 'activity_event') {
          return (
            <div key={entry.id} className="rounded-2xl border border-dashed border-surface-200 bg-surface-50 px-4 py-3 text-sm text-surface-600 dark:border-surface-800 dark:bg-surface-900/60 dark:text-surface-300">
              <div className="flex items-center justify-between gap-3">
                <span>{entry.activity.message}</span>
                <span className="text-xs text-surface-400">{formatTime(entry.timestamp)}</span>
              </div>
            </div>
          )
        }

        if (entry.type === 'stage_boundary') {
          return (
            <div key={entry.id} className="rounded-2xl border border-primary-200 bg-primary-50 px-4 py-3 dark:border-primary-900/60 dark:bg-primary-950/30">
              <div className="flex items-center justify-between gap-3">
                <div>
                  <div className="text-xs uppercase tracking-wide text-primary-500">Stage</div>
                  <div className="text-sm font-semibold text-primary-800 dark:text-primary-200">
                    {entry.stage.replace(/_/g, ' ')}
                  </div>
                </div>
                {entry.completedStages.length > 0 && (
                  <div className="flex flex-wrap justify-end gap-2">
                    {entry.completedStages.map((stage) => (
                      <Badge key={`${entry.id}:${stage}`} variant="success">
                        {stage}
                      </Badge>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )
        }

        if (entry.type === 'checkpoint_review') {
          return (
            <Card key={entry.id} className="border-warning-200 dark:border-warning-900/60">
              <CardHeader
                title="Checkpoint Ready"
                subtitle={`${entry.checkpointPhase.replace(/_/g, ' ')} · ${formatTime(entry.timestamp)}`}
                action={<Badge variant="warning">Action needed</Badge>}
              />
              <CardBody className="space-y-3">
                <p className="text-sm text-surface-700 dark:text-surface-200">
                  The pipeline is waiting for review before it continues.
                </p>
                <div className="flex flex-wrap gap-2">
                  <Button variant="primary" size="sm" onClick={onApproveCheckpoint}>
                    Approve
                  </Button>
                  <Button variant="secondary" size="sm" onClick={onRequestCheckpointChanges}>
                    Request Changes
                  </Button>
                  <Button variant="ghost" size="sm" onClick={() => onChangeMode?.('review')}>
                    Open Review
                  </Button>
                </div>
              </CardBody>
            </Card>
          )
        }

        return (
          <Card key={entry.id}>
            <CardHeader title="Pipeline Progress" subtitle={formatTime(entry.timestamp)} />
            <CardBody className="space-y-3">
              <div className="flex items-center justify-between gap-3">
                <div>
                  <div className="text-xs uppercase tracking-wide text-surface-400">Phase</div>
                  <div className="text-sm font-medium text-surface-800 dark:text-surface-100">
                    {entry.phase?.replace(/_/g, ' ') || 'Idle'}
                  </div>
                </div>
                {entry.currentStage && <Badge variant="info">{entry.currentStage}</Badge>}
              </div>
              <ProgressBar value={entry.progress} showValue />
              <div className="text-sm text-surface-500 dark:text-surface-400">
                Status: {entry.status}
              </div>
            </CardBody>
          </Card>
        )
      })}
    </div>
  )
}
