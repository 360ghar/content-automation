import React, { useState, useEffect, useRef } from 'react'
import { cn, formatTime } from '../../lib/utils'
import { Avatar } from '../ui/Avatar'
import { Button } from '../ui/Button'
import { TypingIndicator } from './TypingIndicator'
import { InlineActions, InlineAction } from './InlineActions'
import { Copy, RefreshCw, Check } from 'lucide-react'
import { useClipboard } from '../../hooks/useClipboard'
import type { Message } from '../../types'

interface ChatMessageProps {
  message: Message
  showTimestamp?: boolean
  actions?: InlineAction[]
  onRegenerate?: (message: Message) => void
  className?: string
}

const ChatMessage: React.FC<ChatMessageProps> = ({
  message,
  showTimestamp = false,
  actions,
  onRegenerate,
  className,
}) => {
  const { copy, copied } = useClipboard()
  const [displayedContent, setDisplayedContent] = useState('')
  const [isTyping, setIsTyping] = useState(false)
  const contentRef = useRef<HTMLDivElement>(null)

  const isUser = message.role === 'user'
  const isSystem = message.role === 'system'
  const isStreaming = message.isStreaming && !message.content

  useEffect(() => {
    setDisplayedContent(message.content)
    setIsTyping(message.isStreaming === true && message.content.length > 0)
  }, [message.content, message.isStreaming])

  const handleRegenerate = () => onRegenerate?.(message)

  const renderMarkdown = (content: string) => {
    const parts = content.split(/(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)/g)

    return parts.map((part, index) => {
      if (part.startsWith('**') && part.endsWith('**')) {
        return <strong key={index}>{part.slice(2, -2)}</strong>
      }
      if (part.startsWith('*') && part.endsWith('*')) {
        return <em key={index}>{part.slice(1, -1)}</em>
      }
      if (part.startsWith('`') && part.endsWith('`')) {
        return (
          <code
            key={index}
            className="px-1.5 py-0.5 bg-surface-100 dark:bg-surface-800 rounded text-sm font-mono"
          >
            {part.slice(1, -1)}
          </code>
        )
      }
      // React JSX auto-escapes text content so raw HTML in plain text
      // parts is rendered as literal text, not interpreted as HTML.
      // This is explicitly safe — do NOT use dangerouslySetInnerHTML here.
      return <span key={index}>{part}</span>
    })
  }

  if (isStreaming) {
    return (
      <div className={cn('flex gap-3', className)}>
        <Avatar size="sm" name="AI" className="shrink-0" />
        <div className="flex-1">
          <TypingIndicator />
        </div>
      </div>
    )
  }

  if (isSystem) {
    return (
      <div className={cn('flex justify-center', className)}>
        <div className="px-4 py-2 bg-surface-100 dark:bg-surface-800 rounded-full text-sm text-surface-500 dark:text-surface-400 text-center max-w-[80%]">
          {message.content}
        </div>
      </div>
    )
  }

  return (
    <div
      className={cn(
        'flex gap-3',
        isUser ? 'flex-row-reverse' : 'flex-row',
        className
      )}
    >
      {!isUser && (
        <Avatar size="sm" name="AI" className="shrink-0 mt-1" />
      )}
      <div
        className={cn(
          'flex flex-col max-w-[75%]',
          isUser ? 'items-end' : 'items-start'
        )}
      >
        <div
          className={cn(
            'px-4 py-3 rounded-2xl',
            isUser
              ? 'bg-primary-500 text-white rounded-br-md'
              : 'bg-surface-100 dark:bg-surface-800 text-surface-900 dark:text-surface-100 rounded-bl-md'
          )}
        >
          <div
            ref={contentRef}
            className={cn(
              'text-sm whitespace-pre-wrap break-words',
              isTyping && 'after:content-["|"] after:animate-pulse'
            )}
          >
            {renderMarkdown(displayedContent)}
          </div>
        </div>
        
        {!isUser && !message.isStreaming && (
          <div className="flex items-center gap-1 mt-1 opacity-0 group-hover:opacity-100 transition-opacity">
            <Button
              variant="ghost"
              size="sm"
              onClick={() => copy(message.content)}
              className="h-6 w-6 p-0 text-surface-400 hover:text-surface-600"
              aria-label="Copy message"
            >
              {copied ? <Check className="h-3 w-3" /> : <Copy className="h-3 w-3" />}
            </Button>
            {onRegenerate && (
              <Button
                variant="ghost"
                size="sm"
                onClick={handleRegenerate}
                className="h-6 w-6 p-0 text-surface-400 hover:text-surface-600"
                aria-label="Regenerate response"
              >
                <RefreshCw className="h-3 w-3" />
              </Button>
            )}
          </div>
        )}
        
        {actions && actions.length > 0 && !message.isStreaming && !isUser && (
          <InlineActions actions={actions} className="mt-2" />
        )}
        
        {showTimestamp && (
          <span className="text-xs text-surface-400 dark:text-surface-500 mt-1">
            {formatTime(message.created_at)}
          </span>
        )}
      </div>
    </div>
  )
}

export { ChatMessage }