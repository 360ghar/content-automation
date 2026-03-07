import React, { useMemo, useState } from 'react'
import { Badge } from '../ui/Badge'
import { Button } from '../ui/Button'
import type {
  ArtifactInspectorSelection,
  AssetDetails,
  ProjectArtifact,
  ProjectDetails,
  ShotDetails,
} from './types'
import {
  CheckCircle2,
  Copy,
  FileCode2,
  FileText,
  Music2,
  PanelRightClose,
  PlayCircle,
  Sparkles,
  X,
} from 'lucide-react'

interface ArtifactInspectorProps {
  details: ProjectDetails
  selection: ArtifactInspectorSelection | null
  isPinned: boolean
  onResumeAutoFollow: () => void
  onClose?: () => void
}

type ResolvedInspectorItem =
  | { type: 'artifact'; value: ProjectArtifact }
  | { type: 'asset'; value: AssetDetails }
  | { type: 'shot'; value: ShotDetails }

const STATUS_VARIANTS: Record<string, 'default' | 'success' | 'warning' | 'error' | 'info'> = {
  completed: 'success',
  complete: 'success',
  passed: 'success',
  generating: 'info',
  in_progress: 'info',
  running: 'info',
  checkpoint: 'warning',
  failed: 'error',
}

const CopyButton: React.FC<{ text: string }> = ({ text }) => {
  const [copied, setCopied] = useState(false)

  const handleCopy = async () => {
    await navigator.clipboard.writeText(text)
    setCopied(true)
    setTimeout(() => setCopied(false), 1500)
  }

  return (
    <button
      type="button"
      onClick={handleCopy}
      className="rounded-lg p-2 text-surface-500 transition-colors hover:bg-surface-100 hover:text-surface-700 dark:text-surface-400 dark:hover:bg-surface-800 dark:hover:text-surface-200"
      title={copied ? 'Copied' : 'Copy'}
    >
      {copied ? <CheckCircle2 className="h-4 w-4 text-success-500" /> : <Copy className="h-4 w-4" />}
    </button>
  )
}

function artifactMediaKind(artifact: ProjectArtifact): 'image' | 'video' | 'audio' | 'text' | 'json' {
  const mime = String(artifact.mimeType || '').toLowerCase()
  const url = String(artifact.url || '').toLowerCase()
  const kind = String(artifact.artifactKind || '').toLowerCase()

  if (mime.startsWith('image/') || /\.(png|jpe?g|webp|gif)$/.test(url) || kind.includes('image')) {
    return 'image'
  }
  if (mime.startsWith('video/') || /\.(mp4|mov|webm|m4v)$/.test(url) || kind.includes('video')) {
    return 'video'
  }
  if (mime.startsWith('audio/') || /\.(mp3|wav|m4a|aac|ogg)$/.test(url) || kind.includes('audio')) {
    return 'audio'
  }
  if (kind.includes('json')) {
    return 'json'
  }
  return 'text'
}

function resolveSelection(
  details: ProjectDetails,
  selection: ArtifactInspectorSelection | null
): ResolvedInspectorItem | null {
  if (!selection) {
    return null
  }

  if (selection.type === 'artifact') {
    const artifact = details.livePacket.artifacts.find((item) => item.id === selection.id)
    return artifact ? { type: 'artifact', value: artifact } : null
  }

  if (selection.type === 'asset') {
    const asset = details.assets.find((item) => item.id === selection.id)
    return asset ? { type: 'asset', value: asset } : null
  }

  const shot = details.shots.find((item) => item.id === selection.id)
  return shot ? { type: 'shot', value: shot } : null
}

function renderMetadata(metadata: Record<string, unknown>) {
  const entries = Object.entries(metadata)
  if (entries.length === 0) {
    return null
  }

  return (
    <section className="space-y-2">
      <div className="flex items-center gap-2 text-sm font-medium text-surface-700 dark:text-surface-300">
        <FileCode2 className="h-4 w-4" />
        Metadata
      </div>
      <pre className="overflow-x-auto rounded-2xl bg-surface-950 p-4 text-xs text-surface-100">
        {JSON.stringify(metadata, null, 2)}
      </pre>
    </section>
  )
}

function renderMediaPreview(url?: string, thumbnailUrl?: string, label?: string) {
  const resolvedUrl = url || thumbnailUrl
  if (!resolvedUrl) {
    return (
      <div className="flex h-56 items-center justify-center rounded-2xl border border-dashed border-surface-300 bg-surface-50 text-surface-400 dark:border-surface-700 dark:bg-surface-900/70 dark:text-surface-500">
        <Sparkles className="h-8 w-8" />
      </div>
    )
  }

  const loweredUrl = resolvedUrl.toLowerCase()
  if (/\.(mp4|mov|webm|m4v)$/.test(loweredUrl)) {
    return <video src={resolvedUrl} controls className="max-h-[28rem] w-full rounded-2xl bg-black object-contain" />
  }
  if (/\.(mp3|wav|m4a|aac|ogg)$/.test(loweredUrl)) {
    return (
      <div className="rounded-2xl bg-surface-50 p-5 dark:bg-surface-900/70">
        <div className="mb-3 flex items-center gap-2 text-sm font-medium text-surface-700 dark:text-surface-300">
          <Music2 className="h-4 w-4" />
          {label || 'Audio preview'}
        </div>
        <audio src={resolvedUrl} controls className="w-full" />
      </div>
    )
  }

  return <img src={resolvedUrl} alt={label || 'Artifact preview'} className="max-h-[28rem] w-full rounded-2xl bg-surface-50 object-contain dark:bg-surface-900/70" />
}

function ArtifactPanel({ artifact }: { artifact: ProjectArtifact }) {
  const kind = artifactMediaKind(artifact)
  const textContent = artifact.fullText || artifact.previewText || ''

  return (
    <div className="space-y-5">
      {(kind === 'image' || kind === 'video' || kind === 'audio') && (
        <section>{renderMediaPreview(artifact.url, artifact.thumbnailUrl, artifact.title)}</section>
      )}

      {textContent && (
        <section className="space-y-2">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 text-sm font-medium text-surface-700 dark:text-surface-300">
              <FileText className="h-4 w-4" />
              Content
            </div>
            <CopyButton text={textContent} />
          </div>
          <pre className="max-h-[26rem] overflow-auto whitespace-pre-wrap rounded-2xl bg-surface-50 p-4 text-sm text-surface-700 dark:bg-surface-950 dark:text-surface-200">
            {textContent}
          </pre>
        </section>
      )}

      {kind === 'json' && renderMetadata(artifact.metadata)}
      {kind !== 'json' && renderMetadata(artifact.metadata)}
    </div>
  )
}

function AssetPanel({ asset }: { asset: AssetDetails }) {
  const promptText = asset.prompt.full || asset.prompt.positive

  return (
    <div className="space-y-5">
      <section>{renderMediaPreview(asset.fileUrl, asset.thumbnail, asset.name)}</section>

      {promptText && (
        <section className="space-y-2">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 text-sm font-medium text-surface-700 dark:text-surface-300">
              <Sparkles className="h-4 w-4" />
              Prompt
            </div>
            <CopyButton text={promptText} />
          </div>
          <pre className="max-h-[20rem] overflow-auto whitespace-pre-wrap rounded-2xl bg-surface-50 p-4 text-sm text-surface-700 dark:bg-surface-950 dark:text-surface-200">
            {promptText}
          </pre>
        </section>
      )}

      {asset.qcResult && (
        <section className="space-y-2 rounded-2xl border border-surface-200 p-4 dark:border-surface-800">
          <div className="text-sm font-medium text-surface-700 dark:text-surface-300">QC</div>
          <div className="flex items-center gap-3">
            <div className="text-3xl font-semibold text-surface-900 dark:text-surface-100">{asset.qcResult.score}</div>
            <Badge variant={asset.qcResult.passed ? 'success' : 'error'}>
              {asset.qcResult.passed ? 'Passed' : 'Failed'}
            </Badge>
          </div>
        </section>
      )}

      {renderMetadata(asset.generationParams)}
    </div>
  )
}

function ShotPanel({ shot }: { shot: ShotDetails }) {
  const promptText = shot.prompt.text || shot.actionDescription || ''

  return (
    <div className="space-y-5">
      <section>{renderMediaPreview(shot.videoAsset?.fileUrl || shot.frameAsset?.fileUrl, shot.frameAsset?.thumbnail, `Shot ${shot.number}`)}</section>

      <section className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <div className="rounded-2xl border border-surface-200 p-4 dark:border-surface-800">
          <div className="text-xs uppercase tracking-wide text-surface-500 dark:text-surface-400">Shot Type</div>
          <div className="mt-1 text-sm font-medium text-surface-800 dark:text-surface-200">{shot.shotType.replace(/_/g, ' ')}</div>
        </div>
        <div className="rounded-2xl border border-surface-200 p-4 dark:border-surface-800">
          <div className="text-xs uppercase tracking-wide text-surface-500 dark:text-surface-400">Duration</div>
          <div className="mt-1 text-sm font-medium text-surface-800 dark:text-surface-200">{shot.duration}s</div>
        </div>
      </section>

      {promptText && (
        <section className="space-y-2">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 text-sm font-medium text-surface-700 dark:text-surface-300">
              <PlayCircle className="h-4 w-4" />
              Prompt / Action
            </div>
            <CopyButton text={promptText} />
          </div>
          <pre className="max-h-[18rem] overflow-auto whitespace-pre-wrap rounded-2xl bg-surface-50 p-4 text-sm text-surface-700 dark:bg-surface-950 dark:text-surface-200">
            {promptText}
          </pre>
        </section>
      )}

      {shot.dialogue.length > 0 && (
        <section className="space-y-2">
          <div className="text-sm font-medium text-surface-700 dark:text-surface-300">Dialogue</div>
          <div className="space-y-2">
            {shot.dialogue.map((line, index) => (
              <div key={`${line.characterId}-${index}`} className="rounded-2xl border border-surface-200 p-4 dark:border-surface-800">
                <div className="text-sm font-medium text-surface-800 dark:text-surface-200">{line.characterName}</div>
                <div className="mt-1 text-sm text-surface-600 dark:text-surface-400">{line.line}</div>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  )
}

export const ArtifactInspector: React.FC<ArtifactInspectorProps> = ({
  details,
  selection,
  isPinned,
  onResumeAutoFollow,
  onClose,
}) => {
  const resolvedItem = useMemo(() => resolveSelection(details, selection), [details, selection])

  if (!resolvedItem) {
    return (
      <div className="flex h-full flex-col items-center justify-center gap-3 rounded-[2rem] border border-dashed border-surface-300 bg-white/80 p-8 text-center dark:border-surface-700 dark:bg-surface-900/70">
        <PanelRightClose className="h-8 w-8 text-surface-400 dark:text-surface-500" />
        <div className="text-lg font-semibold text-surface-800 dark:text-surface-200">Inspector ready</div>
        <div className="max-w-sm text-sm text-surface-500 dark:text-surface-400">
          Click a live artifact, asset, or shot to inspect prompts, previews, and intermediate output here.
        </div>
      </div>
    )
  }

  const title =
    resolvedItem.type === 'artifact'
      ? resolvedItem.value.title
      : resolvedItem.type === 'asset'
        ? resolvedItem.value.name
        : `Shot #${resolvedItem.value.number}`
  const subtitle =
    resolvedItem.type === 'artifact'
      ? `${resolvedItem.value.phase.replace(/_/g, ' ')} · ${resolvedItem.value.artifactKind.replace(/_/g, ' ')}`
      : resolvedItem.type === 'asset'
        ? `${resolvedItem.value.type.replace(/_/g, ' ')} · ${resolvedItem.value.id}`
        : `${resolvedItem.value.shotType.replace(/_/g, ' ')} · ${resolvedItem.value.id}`
  const status =
    resolvedItem.type === 'artifact'
      ? resolvedItem.value.status
      : resolvedItem.value.status

  return (
    <div className="flex h-full flex-col overflow-hidden rounded-[2rem] border border-surface-200 bg-white shadow-soft dark:border-surface-800 dark:bg-surface-900">
      <div className="border-b border-surface-200 px-5 py-4 dark:border-surface-800">
        <div className="mb-3 flex items-start justify-between gap-3">
          <div className="min-w-0">
            <div className="truncate text-lg font-semibold text-surface-900 dark:text-surface-100">{title}</div>
            <div className="mt-1 text-sm text-surface-500 dark:text-surface-400">{subtitle}</div>
          </div>
          <div className="flex items-center gap-2">
            {isPinned && (
              <Button type="button" variant="ghost" size="sm" onClick={onResumeAutoFollow}>
                Resume live follow
              </Button>
            )}
            {onClose && (
              <button
                type="button"
                onClick={onClose}
                className="rounded-lg p-2 text-surface-500 transition-colors hover:bg-surface-100 hover:text-surface-700 dark:text-surface-400 dark:hover:bg-surface-800 dark:hover:text-surface-200"
              >
                <X className="h-4 w-4" />
              </button>
            )}
          </div>
        </div>
        <div className="flex items-center gap-2">
          <Badge variant={STATUS_VARIANTS[status] || 'default'}>{status}</Badge>
          <Badge variant="default">{resolvedItem.type}</Badge>
        </div>
      </div>

      <div className="flex-1 overflow-auto p-5">
        {resolvedItem.type === 'artifact' && <ArtifactPanel artifact={resolvedItem.value} />}
        {resolvedItem.type === 'asset' && <AssetPanel asset={resolvedItem.value} />}
        {resolvedItem.type === 'shot' && <ShotPanel shot={resolvedItem.value} />}
      </div>
    </div>
  )
}

export default ArtifactInspector
