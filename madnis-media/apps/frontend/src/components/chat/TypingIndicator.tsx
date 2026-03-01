import React from 'react'
import { cn } from '../../lib/utils'

interface TypingIndicatorProps {
  className?: string
}

const TypingIndicator: React.FC<TypingIndicatorProps> = ({ className }) => {
  return (
    <div className={cn('flex items-center gap-2 text-surface-500 dark:text-surface-400', className)}>
      <div className="flex gap-1">
        <span className="w-2 h-2 bg-current rounded-full animate-bounce [animation-delay:0ms]" />
        <span className="w-2 h-2 bg-current rounded-full animate-bounce [animation-delay:150ms]" />
        <span className="w-2 h-2 bg-current rounded-full animate-bounce [animation-delay:300ms]" />
      </div>
      <span className="text-sm italic">AI is thinking...</span>
    </div>
  )
}

export { TypingIndicator }