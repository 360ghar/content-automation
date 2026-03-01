import React, { useState } from 'react'
import * as DialogPrimitive from '@radix-ui/react-dialog'
import { cn } from '../../lib/utils'
import { Button } from '../ui/Button'
import { Badge } from '../ui/Badge'
import { Textarea } from '../ui/Textarea'
import {
  X,
  RefreshCcw,
  Upload,
  Copy,
  FileText,
} from 'lucide-react'
import type { Asset } from './AssetCard'

interface RegenerateModalProps {
  open: boolean
  onClose: () => void
  asset: Asset
  onRegenerate: (feedback?: string) => void
  onEditPrompt?: (prompt: string) => void
  onUploadReplacement?: (file: File) => void
}

type RegenerateMode = 'feedback' | 'prompt' | 'upload'

const RegenerateModal: React.FC<RegenerateModalProps> = ({
  open,
  onClose,
  asset,
  onRegenerate,
  onEditPrompt,
  onUploadReplacement,
}) => {
  const [mode, setMode] = useState<RegenerateMode>('feedback')
  const [feedback, setFeedback] = useState('')
  const [editedPrompt, setEditedPrompt] = useState(asset.prompt || '')

  const handleSubmit = () => {
    if (mode === 'feedback') {
      onRegenerate(feedback)
    } else if (mode === 'prompt' && onEditPrompt) {
      onEditPrompt(editedPrompt)
    }
    onClose()
  }

  const handleFileUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (file && onUploadReplacement) {
      onUploadReplacement(file)
      onClose()
    }
  }

  const modes = [
    {
      id: 'feedback' as RegenerateMode,
      icon: FileText,
      title: 'Quick Feedback',
      description: 'Describe what to change',
    },
    {
      id: 'prompt' as RegenerateMode,
      icon: Copy,
      title: 'Edit Prompt',
      description: 'Modify the full prompt',
    },
    {
      id: 'upload' as RegenerateMode,
      icon: Upload,
      title: 'Upload Replacement',
      description: 'Use your own asset',
    },
  ]

  return (
    <DialogPrimitive.Root open={open} onOpenChange={(isOpen) => !isOpen && onClose()}>
      <DialogPrimitive.Portal>
        <DialogPrimitive.Overlay
          className={cn(
            'fixed inset-0 z-50 bg-black/60 backdrop-blur-sm',
            'data-[state=open]:animate-fade-in data-[state=closed]:animate-fade-out'
          )}
        />
        <DialogPrimitive.Content
          className={cn(
            'fixed left-1/2 top-1/2 z-50 -translate-x-1/2 -translate-y-1/2',
            'w-[calc(100%-2rem)] max-w-2xl',
            'bg-white dark:bg-surface-900 rounded-2xl shadow-2xl',
            'border border-surface-200 dark:border-surface-800',
            'overflow-hidden',
            'data-[state=open]:animate-scale-in data-[state=closed]:animate-scale-out'
          )}
        >
          <div className="flex items-center justify-between px-6 py-4 border-b border-surface-200 dark:border-surface-800">
            <div className="flex items-center gap-3">
              <div className="p-2 rounded-xl bg-primary-100 dark:bg-primary-900/30">
                <RefreshCcw className="h-5 w-5 text-primary-600 dark:text-primary-400" />
              </div>
              <div>
                <DialogPrimitive.Title className="text-lg font-semibold text-surface-900 dark:text-surface-100">
                  Regenerate Asset
                </DialogPrimitive.Title>
                <DialogPrimitive.Description className="text-sm text-surface-500 dark:text-surface-400">
                  Choose how you'd like to regenerate this asset
                </DialogPrimitive.Description>
              </div>
            </div>
            <DialogPrimitive.Close asChild>
              <button
                className={cn(
                  'rounded-lg p-2 text-surface-400 hover:text-surface-600',
                  'hover:bg-surface-100 dark:hover:bg-surface-800',
                  'transition-colors duration-200'
                )}
                aria-label="Close"
              >
                <X className="h-5 w-5" />
              </button>
            </DialogPrimitive.Close>
          </div>

          <div className="p-6">
            <div className="flex gap-6">
              <div className="flex-shrink-0">
                <div className="w-32 h-32 rounded-xl overflow-hidden bg-surface-100 dark:bg-surface-800">
                  <img
                    src={asset.thumbnail}
                    alt={asset.name}
                    className="w-full h-full object-cover"
                  />
                </div>
                <p className="mt-2 text-sm font-medium text-surface-900 dark:text-surface-100 text-center">
                  {asset.name}
                </p>
                <Badge variant="default" size="sm" className="mt-1 mx-auto block w-fit capitalize">
                  {asset.type}
                </Badge>
              </div>

              <div className="flex-1 space-y-4">
                {asset.specification && Object.keys(asset.specification).length > 0 && (
                  <div className="p-3 bg-surface-50 dark:bg-surface-800 rounded-xl">
                    <h4 className="text-xs font-medium text-surface-500 mb-2">Specification Reminder</h4>
                    <div className="space-y-1">
                      {Object.entries(asset.specification).slice(0, 3).map(([key, value]) => (
                        <div key={key} className="flex justify-between text-sm">
                          <span className="text-surface-500 capitalize">
                            {key.replace(/_/g, ' ')}
                          </span>
                          <span className="text-surface-700 dark:text-surface-300 font-medium truncate max-w-[150px]">
                            {value as string}
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                <div className="flex gap-2">
                  {modes.map((m) => (
                    <button
                      key={m.id}
                      onClick={() => setMode(m.id)}
                      className={cn(
                        'flex-1 p-3 rounded-xl border transition-all text-center',
                        mode === m.id
                          ? 'border-primary-500 bg-primary-50 dark:bg-primary-900/20'
                          : 'border-surface-200 dark:border-surface-700 hover:border-surface-300'
                      )}
                    >
                      <m.icon
                        className={cn(
                          'h-5 w-5 mx-auto mb-1',
                          mode === m.id
                            ? 'text-primary-600 dark:text-primary-400'
                            : 'text-surface-400'
                        )}
                      />
                      <p
                        className={cn(
                          'text-sm font-medium',
                          mode === m.id
                            ? 'text-primary-700 dark:text-primary-300'
                            : 'text-surface-700 dark:text-surface-300'
                        )}
                      >
                        {m.title}
                      </p>
                      <p className="text-xs text-surface-500 mt-0.5">{m.description}</p>
                    </button>
                  ))}
                </div>

                {mode === 'feedback' && (
                  <Textarea
                    label="Feedback"
                    placeholder="e.g., Make the colors more vibrant, change the expression to be happier..."
                    value={feedback}
                    onChange={(e) => setFeedback(e.target.value)}
                    autoGrow
                    minRows={3}
                    maxRows={6}
                  />
                )}

                {mode === 'prompt' && (
                  <Textarea
                    label="Full Prompt"
                    value={editedPrompt}
                    onChange={(e) => setEditedPrompt(e.target.value)}
                    autoGrow
                    minRows={4}
                    maxRows={8}
                  />
                )}

                {mode === 'upload' && (
                  <div className="space-y-3">
                    <label
                      className={cn(
                        'flex flex-col items-center justify-center',
                        'w-full h-32 rounded-xl border-2 border-dashed',
                        'border-surface-300 dark:border-surface-600',
                        'hover:border-primary-500 hover:bg-primary-50/50 dark:hover:bg-primary-900/10',
                        'cursor-pointer transition-colors'
                      )}
                    >
                      <Upload className="h-8 w-8 text-surface-400 mb-2" />
                      <span className="text-sm text-surface-500">
                        Click to upload or drag and drop
                      </span>
                      <span className="text-xs text-surface-400 mt-1">
                        PNG, JPG, WebP up to 10MB
                      </span>
                      <input
                        type="file"
                        accept="image/*"
                        className="hidden"
                        onChange={handleFileUpload}
                      />
                    </label>
                  </div>
                )}
              </div>
            </div>
          </div>

          <div className="px-6 py-4 border-t border-surface-200 dark:border-surface-800 bg-surface-50 dark:bg-surface-800/50">
            <div className="flex items-center justify-between">
              <Button variant="ghost" onClick={onClose}>
                Cancel
              </Button>
              {mode !== 'upload' && (
                <Button
                  variant="primary"
                  onClick={handleSubmit}
                  leftIcon={<RefreshCcw className="h-4 w-4" />}
                  disabled={
                    (mode === 'feedback' && !feedback.trim()) ||
                    (mode === 'prompt' && !editedPrompt.trim())
                  }
                >
                  Regenerate
                </Button>
              )}
            </div>
          </div>
        </DialogPrimitive.Content>
      </DialogPrimitive.Portal>
    </DialogPrimitive.Root>
  )
}

export { RegenerateModal }
export type { RegenerateModalProps }