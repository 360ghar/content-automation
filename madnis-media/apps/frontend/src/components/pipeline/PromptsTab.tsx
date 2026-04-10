import React, { useState } from 'react'
import { cn } from '../../lib/utils'
import { Prompt } from './types'
import { Card } from '../ui/Card'
import { Badge } from '../ui/Badge'
import { Button } from '../ui/Button'
import { Copy, Check } from 'lucide-react'
import { useClipboard } from '../../hooks/useClipboard'

interface PromptsTabProps {
  prompts: Prompt[]
  onEdit?: (prompt: Prompt) => void
  onRegenerate?: (prompt: Prompt) => void
  className?: string
}

const PromptsTab: React.FC<PromptsTabProps> = ({
  prompts,
  onEdit,
  onRegenerate,
  className,
}) => {
  const [filter, setFilter] = useState<'all' | 'asset' | 'shot' | 'audio'>('all')

  const filteredPrompts = prompts.filter((p) => filter === 'all' || p.type === filter)

  const typeLabels: Record<string, string> = {
    asset: 'Asset',
    shot: 'Shot',
    audio: 'Audio',
  }

  return (
    <div className={cn('space-y-4', className)}>
      <div className="flex items-center gap-2">
        {(['all', 'asset', 'shot', 'audio'] as const).map((type) => (
          <button
            key={type}
            onClick={() => setFilter(type)}
            className={cn(
              'px-3 py-1.5 text-sm font-medium rounded-lg transition-colors',
              filter === type
                ? 'bg-primary-100 text-primary-700'
                : 'text-surface-500 dark:text-surface-400 hover:text-surface-700 dark:hover:text-surface-200 hover:bg-surface-100 dark:hover:bg-surface-800'
            )}
          >
            {type === 'all' ? 'All' : typeLabels[type]}
          </button>
        ))}
      </div>

      <div className="space-y-3">
        {filteredPrompts.map((prompt) => (
          <Card key={prompt.id} className="p-4">
            <div className="flex items-start justify-between gap-4 mb-3">
              <div className="flex items-center gap-2">
                <Badge variant={prompt.type === 'shot' ? 'info' : prompt.type === 'asset' ? 'success' : 'default'}>
                  {typeLabels[prompt.type]}
                </Badge>
                {prompt.phase && (
                  <Badge variant="default">
                    {prompt.phase.replace(/_/g, ' ')}
                  </Badge>
                )}
                {prompt.qcScore !== undefined && (
                  <Badge
                    variant={
                      prompt.qcScore >= 90 ? 'success' :
                      prompt.qcScore >= 70 ? 'warning' : 'error'
                    }
                  >
                    QC: {prompt.qcScore}%
                  </Badge>
                )}
                <Badge
                  variant={
                    prompt.status === 'complete' ? 'success' :
                    prompt.status === 'generating' ? 'info' :
                    prompt.status === 'failed' ? 'error' : 'default'
                  }
                >
                  {prompt.status}
                </Badge>
              </div>
              <div className="flex items-center gap-2">
                <CopyPromptButton text={prompt.text} />
                {prompt.editable !== false && (onEdit || onRegenerate) && (
                  <>
                    {onEdit && (
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => onEdit(prompt)}
                      >
                        Edit
                      </Button>
                    )}
                    {onRegenerate && (
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() => onRegenerate(prompt)}
                      >
                        Regenerate
                      </Button>
                    )}
                  </>
                )}
              </div>
            </div>

            <p className={cn(
              'text-sm text-surface-700 dark:text-surface-300 mb-3 font-mono bg-surface-50 dark:bg-surface-800 p-3 rounded-lg',
              prompt.isStreaming && 'border border-primary-200 dark:border-primary-800'
            )}>
              {prompt.text}
            </p>

            {prompt.negativePrompt && (
              <details className="mb-3 rounded-lg border border-surface-200 px-3 py-2 dark:border-surface-700">
                <summary className="cursor-pointer text-xs font-medium uppercase tracking-wide text-surface-500 dark:text-surface-400">
                  Negative Prompt
                </summary>
                <p className="mt-2 whitespace-pre-wrap text-sm text-surface-600 dark:text-surface-300">
                  {prompt.negativePrompt}
                </p>
              </details>
            )}

            {prompt.references.length > 0 && (
              <div className="mb-3">
                <span className="text-xs text-surface-500 mb-2 block">References</span>
                <div className="flex gap-2">
                  {prompt.references.map((ref, idx) => (
                    <div key={idx} className="relative">
                      <img
                        src={ref.thumbnail}
                        alt={`Reference ${idx + 1}`}
                        className="w-12 h-12 rounded object-cover border border-surface-200 dark:border-surface-700"
                      />
                      <span className="absolute -bottom-1 -right-1 text-[10px] bg-surface-700 text-white px-1 rounded">
                        {Math.round(ref.weight * 100)}%
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {prompt.referencesRaw && Object.keys(prompt.referencesRaw).length > 0 && (
              <details className="mb-3 rounded-lg border border-surface-200 px-3 py-2 dark:border-surface-700">
                <summary className="cursor-pointer text-xs font-medium uppercase tracking-wide text-surface-500 dark:text-surface-400">
                  Reference Payload
                </summary>
                <pre className="mt-2 overflow-x-auto whitespace-pre-wrap rounded-lg bg-surface-50 p-3 text-xs text-surface-600 dark:bg-surface-800 dark:text-surface-300">
                  {JSON.stringify(prompt.referencesRaw, null, 2)}
                </pre>
              </details>
            )}

            {prompt.params && Object.keys(prompt.params).length > 0 && (
              <details className="rounded-lg border border-surface-200 px-3 py-2 dark:border-surface-700">
                <summary className="cursor-pointer text-xs font-medium uppercase tracking-wide text-surface-500 dark:text-surface-400">
                  Parameters
                </summary>
                <div className="mt-2 flex flex-wrap gap-2">
                  {Object.entries(prompt.params).map(([key, value]) => (
                    <span
                      key={key}
                      className="text-xs bg-surface-100 dark:bg-surface-800 text-surface-600 dark:text-surface-300 px-2 py-1 rounded"
                    >
                      {key}: {String(value)}
                    </span>
                  ))}
                </div>
              </details>
            )}
          </Card>
        ))}
      </div>
    </div>
  )
}

interface CopyPromptButtonProps {
  text: string
}

const CopyPromptButton: React.FC<CopyPromptButtonProps> = ({ text }) => {
  const { copy, copied } = useClipboard()

  return (
    <Button
      variant="ghost"
      size="sm"
      onClick={() => copy(text)}
      className="h-8 w-8 p-0"
      aria-label="Copy prompt"
    >
      {copied ? (
        <Check className="h-4 w-4 text-success-500" />
      ) : (
        <Copy className="h-4 w-4" />
      )}
    </Button>
  )
}

export { PromptsTab }
