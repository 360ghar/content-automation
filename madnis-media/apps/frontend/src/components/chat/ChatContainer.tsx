import React, { useRef, useEffect, useLayoutEffect, useState, useCallback } from 'react'
import { cn } from '../../lib/utils'
import { ChatMessage } from './ChatMessage'
import { TypingIndicator } from './TypingIndicator'
import { PipelineChatFeed } from './PipelineChatFeed'
import type { Message } from '../../types'
import type { InlineAction } from './InlineActions'

interface ChatContainerProps {
  messages: Message[]
  isLoading?: boolean
  isStreaming?: boolean
  onLoadMore?: () => void
  hasMore?: boolean
  onRegenerate?: (message: Message) => void
  actions?: Map<string, InlineAction[]>
  className?: string
  /** Show pipeline feed entries inline after chat messages */
  showPipelineFeed?: boolean
  /** Project ID for pipeline feed (required when showPipelineFeed is true) */
  projectId?: string
  /** Aspect ratio for skeleton loaders */
  aspectRatio?: string
}

const ChatContainer: React.FC<ChatContainerProps> = ({
  messages,
  isLoading = false,
  isStreaming = false,
  onLoadMore,
  hasMore = false,
  onRegenerate,
  actions,
  className,
  showPipelineFeed = false,
  projectId,
  aspectRatio,
}) => {
  const containerRef = useRef<HTMLDivElement>(null)
  const bottomRef = useRef<HTMLDivElement>(null)
  const [shouldAutoScroll, setShouldAutoScroll] = useState(true)
  const [isLoadingMore, setIsLoadingMore] = useState(false)
  const scrollHeightBeforeRenderRef = useRef<number | null>(null)
  const isRestoringScrollRef = useRef(false)

  const scrollToBottom = useCallback(() => {
    if (bottomRef.current && shouldAutoScroll) {
      bottomRef.current.scrollIntoView({ behavior: 'smooth' })
    }
  }, [shouldAutoScroll])

  useEffect(() => {
    scrollToBottom()
  }, [messages, scrollToBottom])

  // After React re-renders (before paint), restore scroll position if we were loading more.
  // useLayoutEffect runs synchronously after DOM mutations, preventing visible scroll jumps
  // that would occur with useEffect (which runs after the browser has painted).
  useLayoutEffect(() => {
    if (isRestoringScrollRef.current && containerRef.current && scrollHeightBeforeRenderRef.current !== null) {
      const newScrollHeight = containerRef.current.scrollHeight
      containerRef.current.scrollTop = newScrollHeight - scrollHeightBeforeRenderRef.current
      scrollHeightBeforeRenderRef.current = null
      isRestoringScrollRef.current = false
      setIsLoadingMore(false)
    }
  }, [isLoadingMore])

  const handleScroll = useCallback(() => {
    if (!containerRef.current) return

    const { scrollTop, scrollHeight, clientHeight } = containerRef.current
    const isNearBottom = scrollHeight - scrollTop - clientHeight < 100
    setShouldAutoScroll(isNearBottom)

    if (scrollTop === 0 && hasMore && onLoadMore && !isLoadingMore) {
      setIsLoadingMore(true)
      scrollHeightBeforeRenderRef.current = scrollHeight
      isRestoringScrollRef.current = true
      onLoadMore()
    }
  }, [hasMore, onLoadMore, isLoadingMore])

  return (
    <div
      ref={containerRef}
      onScroll={handleScroll}
      className={cn(
        'flex-1 overflow-y-auto scrollbar-thin',
        'flex flex-col gap-4 p-4',
        className
      )}
    >
      {isLoadingMore && (
        <div className="flex justify-center py-4">
          <div className="h-6 w-6 border-2 border-primary-500 border-t-transparent rounded-full animate-spin" />
        </div>
      )}

      {messages.length === 0 && !isLoading ? (
        <div className="flex-1 flex items-center justify-center">
          <div className="text-center text-surface-500 dark:text-surface-400">
            <p className="text-lg font-medium">Start the conversation</p>
            <p className="text-sm mt-1">Describe your video idea to begin</p>
          </div>
        </div>
      ) : (
        messages.map((message) => (
          <div key={message.id} className="group">
            <ChatMessage
              message={message}
              showTimestamp
              onRegenerate={onRegenerate}
              actions={actions?.get(message.id)}
            />
          </div>
        ))
      )}

      {showPipelineFeed && projectId && (
        <PipelineChatFeed
          projectId={projectId}
          aspectRatio={aspectRatio}
        />
      )}

      {isStreaming && messages[messages.length - 1]?.isStreaming === false && (
        <TypingIndicator />
      )}

      <div ref={bottomRef} />
    </div>
  )
}

export { ChatContainer }