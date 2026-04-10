import { useEffect, useRef } from 'react'
import { usePipelineChatStore, type PipelineChatEntry } from '@/stores/pipelineChatStore'
import { Badge } from '../ui/Badge'
import { StageCompleteCard } from './StageCompleteCard'
import { ImageSkeleton } from './ImageSkeleton'
import { cn } from '@/lib/utils'
import { buildPipelineChatScrollKey } from './pipelineChatFeedState'

interface PipelineChatFeedProps {
  projectId: string
  aspectRatio?: string
  className?: string
}

function TextStreamBubble({ entry }: { entry: PipelineChatEntry }) {
  return (
    <div className="flex gap-3 animate-fade-in">
      <div className="flex-shrink-0 w-7 h-7 rounded-full bg-primary-100 dark:bg-primary-900/30 flex items-center justify-center mt-0.5">
        <svg className="w-3.5 h-3.5 text-primary-600 dark:text-primary-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 10V3L4 14h7v7l9-11h-7z" />
        </svg>
      </div>
      <div className="flex-1 min-w-0">
        <div className="rounded-2xl rounded-tl-md bg-surface-100 dark:bg-surface-800 px-4 py-3 text-sm text-surface-700 dark:text-surface-300 leading-relaxed">
          <span className="whitespace-pre-wrap break-words">{entry.content}</span>
          {entry.isStreaming && (
            <span className="inline-block w-1.5 h-4 ml-0.5 bg-primary-500 animate-blink rounded-sm align-text-bottom" />
          )}
        </div>
      </div>
    </div>
  )
}

function ImageCompleteBubble({ entry }: { entry: PipelineChatEntry }) {
  return (
    <div className="flex gap-3 animate-fade-in">
      <div className="flex-shrink-0 w-7 h-7 rounded-full bg-success-100 dark:bg-success-900/30 flex items-center justify-center mt-0.5">
        <svg className="w-3.5 h-3.5 text-success-600 dark:text-success-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 16l4.586-4.586a2 2 0 012.828 0L16 16m-2-2l1.586-1.586a2 2 0 012.828 0L20 14m-6-6h.01M6 20h12a2 2 0 002-2V6a2 2 0 00-2-2H6a2 2 0 00-2 2v12a2 2 0 002 2z" />
        </svg>
      </div>
      <div className="flex-1 min-w-0">
        {entry.imageUrl && (
          <img
            src={entry.imageUrl}
            alt={entry.content || 'Generated image'}
            className="rounded-xl max-w-md w-full shadow-soft border border-surface-200 dark:border-surface-700 transition-opacity duration-500"
            loading="lazy"
          />
        )}
        {entry.content && (
          <p className="text-xs text-surface-500 dark:text-surface-400 mt-1.5">{entry.content}</p>
        )}
      </div>
    </div>
  )
}

function PhaseStatusBadge({ entry }: { entry: PipelineChatEntry }) {
  return (
    <div className="flex justify-center my-2 animate-fade-in">
      <Badge variant="info" size="sm" dot>
        {entry.content}
      </Badge>
    </div>
  )
}

function ChatEntryRenderer({
  entry,
  projectId,
  aspectRatio,
}: {
  entry: PipelineChatEntry
  projectId: string
  aspectRatio?: string
}) {
  switch (entry.type) {
    case 'text_stream':
      return <TextStreamBubble entry={entry} />

    case 'image_skeleton':
      return (
        <div className="flex gap-3 animate-fade-in">
          <div className="flex-shrink-0 w-7 h-7" />
          <ImageSkeleton aspectRatio={aspectRatio} label={entry.content || 'Generating image...'} />
        </div>
      )

    case 'image_complete':
      return <ImageCompleteBubble entry={entry} />

    case 'phase_status':
      return <PhaseStatusBadge entry={entry} />

    case 'stage_complete':
      if (entry.stageData) {
        return (
          <StageCompleteCard
            projectId={projectId}
            completed={entry.stageData.completed}
            next={entry.stageData.next}
            canContinue={entry.stageData.canContinue}
            className="my-2"
          />
        )
      }
      return <PhaseStatusBadge entry={entry} />

    default:
      return null
  }
}

export function PipelineChatFeed({ projectId, aspectRatio, className }: PipelineChatFeedProps) {
  const entries = usePipelineChatStore((s) => s.entries)
  const bottomRef = useRef<HTMLDivElement>(null)
  const scrollKey = buildPipelineChatScrollKey(entries)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [scrollKey])

  if (entries.length === 0) {
    return null
  }

  return (
    <div className={cn('flex flex-col gap-4 pb-4', className)}>
      {entries.map((entry) => (
        <ChatEntryRenderer
          key={entry.id}
          entry={entry}
          projectId={projectId}
          aspectRatio={aspectRatio}
        />
      ))}
      <div ref={bottomRef} />
    </div>
  )
}
