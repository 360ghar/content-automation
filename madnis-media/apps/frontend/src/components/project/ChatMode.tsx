import React from 'react'
import { ChatContainer, ChatInput } from '@/components/chat'
import type { Message } from '@/types'

interface ChatModeProps {
  messages: Message[]
  isLoading: boolean
  isStreaming: boolean
  onSendMessage: (content: string) => Promise<void>
  onRegenerateMessage: (message: Message) => Promise<void>
  isCreatingProject?: boolean
}

export const ChatMode: React.FC<ChatModeProps> = ({
  messages,
  isLoading,
  isStreaming,
  onSendMessage,
  onRegenerateMessage,
  isCreatingProject = false,
}) => {
  return (
    <div className="flex-1 flex flex-col min-w-0 overflow-hidden">
      <ChatContainer
        messages={messages}
        isLoading={isLoading}
        isStreaming={isStreaming}
        onRegenerate={onRegenerateMessage}
        className="flex-1"
      />

      <div className="shrink-0 p-4 border-t border-surface-200 dark:border-surface-800 bg-white dark:bg-dark-surface">
        <ChatInput
          onSend={onSendMessage}
          disabled={isStreaming || isLoading || isCreatingProject}
          placeholder="Describe your video idea..."
          className="max-w-3xl mx-auto"
        />
      </div>
    </div>
  )
}
