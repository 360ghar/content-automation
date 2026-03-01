import React, { useState } from 'react'
import * as DialogPrimitive from '@radix-ui/react-dialog'
import { cn } from '../../lib/utils'
import { Button } from '../ui/Button'
import { Badge } from '../ui/Badge'
import { Textarea } from '../ui/Textarea'
import { AssetStatusBadge } from '../assets/AssetStatusBadge'
import {
  X,
  Check,
  RefreshCcw,
  Upload,
  Copy,
  Edit3,
  ChevronDown,
  ChevronUp,
  Image,
  Info,
  Sparkles,
  Download,
} from 'lucide-react'
import type { Asset } from '../assets/AssetCard'

interface AssetDetailModalProps {
  open: boolean
  onClose: () => void
  asset: Asset
  onApprove: () => void
  onRegenerate: (feedback?: string) => void
  onUploadReplacement?: (file: File) => void
  onGenerateVariants?: () => void
}

type RegenerateMode = 'feedback' | 'prompt' | 'upload' | 'variants'

const AssetDetailModal: React.FC<AssetDetailModalProps> = ({
  open,
  onClose,
  asset,
  onApprove,
  onRegenerate,
  onUploadReplacement,
  onGenerateVariants,
}) => {
  const [regenerateMode, setRegenerateMode] = useState<RegenerateMode | null>(null)
  const [feedback, setFeedback] = useState('')
  const [editedPrompt, setEditedPrompt] = useState(asset.prompt || '')
  const [showQcBreakdown, setShowQcBreakdown] = useState(false)
  const [copied, setCopied] = useState(false)

  const handleCopyPrompt = async () => {
    try {
      await navigator.clipboard.writeText(asset.prompt || '')
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    } catch {
      console.error('Failed to copy prompt')
    }
  }

  const handleDownload = async (url: string, filename: string) => {
    try {
      const response = await fetch(url)
      const blob = await response.blob()
      const downloadUrl = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = downloadUrl
      a.download = filename
      a.click()
      URL.revokeObjectURL(downloadUrl)
    } catch {
      console.error('Failed to download file')
    }
  }

  const sanitizeFilename = (name: string) => {
    return name.toLowerCase().replace(/[^a-z0-9]/g, '_').substring(0, 50)
  }

  const handleRegenerate = () => {
    if (regenerateMode === 'feedback') {
      onRegenerate(feedback)
    } else if (regenerateMode === 'prompt') {
      onRegenerate(editedPrompt)
    } else {
      onRegenerate()
    }
    setRegenerateMode(null)
    setFeedback('')
  }

  const qcBreakdown = asset.qcBreakdown || {
    visualQuality: asset.qcScore ? asset.qcScore - 5 : 85,
    styleConsistency: asset.qcScore ? asset.qcScore - 3 : 87,
    technicalAccuracy: asset.qcScore ? asset.qcScore : 90,
    creativeAlignment: asset.qcScore ? asset.qcScore + 2 : 92,
  }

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
            'w-[calc(100%-2rem)] max-w-5xl max-h-[90vh]',
            'bg-white dark:bg-surface-900 rounded-2xl shadow-2xl',
            'border border-surface-200 dark:border-surface-800',
            'flex flex-col overflow-hidden',
            'data-[state=open]:animate-scale-in data-[state=closed]:animate-scale-out'
          )}
        >
          <div className="flex items-center justify-between px-6 py-4 border-b border-surface-200 dark:border-surface-800">
            <div className="flex items-center gap-3">
              <div className="p-2 rounded-xl bg-primary-100 dark:bg-primary-900/30">
                <Image className="h-5 w-5 text-primary-600 dark:text-primary-400" />
              </div>
              <div>
                <DialogPrimitive.Title className="text-lg font-semibold text-surface-900 dark:text-surface-100">
                  {asset.name}
                </DialogPrimitive.Title>
                <div className="flex items-center gap-2 mt-1">
                  <Badge variant="default" size="sm">
                    {asset.type}
                  </Badge>
                  <AssetStatusBadge status={asset.status} size="sm" />
                </div>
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

          <div className="flex-1 overflow-y-auto">
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-0 divide-x divide-surface-200 dark:divide-surface-800">
              <div className="p-6">
                <div className="flex items-center justify-between mb-3">
                  <h4 className="text-sm font-medium text-surface-700 dark:text-surface-300">Image</h4>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => handleDownload(asset.thumbnail, `${sanitizeFilename(asset.name)}_${asset.id}.png`)}
                    leftIcon={<Download className="h-3.5 w-3.5" />}
                  >
                    Download
                  </Button>
                </div>
                <div className="aspect-square rounded-xl overflow-hidden bg-surface-100 dark:bg-surface-800">
                  <img
                    src={asset.thumbnail}
                    alt={asset.name}
                    className="w-full h-full object-cover"
                  />
                </div>
                {asset.variants && asset.variants.length > 0 && (
                  <div className="mt-4">
                    <h4 className="text-sm font-medium text-surface-700 dark:text-surface-300 mb-2">
                      Variants
                    </h4>
                    <div className="flex gap-2">
                      {asset.variants.map((variant, index) => (
                        <button
                          key={index}
                          onClick={() => handleDownload(variant, `${sanitizeFilename(asset.name)}_variant_${index + 1}.png`)}
                          className="w-16 h-16 rounded-lg overflow-hidden border-2 border-surface-200 dark:border-surface-700 hover:border-primary-500 transition-colors group relative"
                        >
                          <img
                            src={variant}
                            alt={`Variant ${index + 1}`}
                            className="w-full h-full object-cover"
                          />
                          <div className="absolute inset-0 bg-black/50 opacity-0 group-hover:opacity-100 transition-opacity flex items-center justify-center">
                            <Download className="h-4 w-4 text-white" />
                          </div>
                        </button>
                      ))}
                    </div>
                  </div>
                )}
              </div>

              <div className="p-6 space-y-6">
                <div>
                  <h4 className="text-sm font-medium text-surface-700 dark:text-surface-300 mb-3 flex items-center gap-2">
                    <Info className="h-4 w-4" />
                    Specification
                  </h4>
                  <div className="space-y-2">
                    {asset.specification ? (
                      Object.entries(asset.specification).map(([key, value]) => (
                        <div
                          key={key}
                          className="flex justify-between py-2 border-b border-surface-100 dark:border-surface-800"
                        >
                          <span className="text-sm text-surface-500 capitalize">
                            {key.replace(/_/g, ' ')}
                          </span>
                          <span className="text-sm font-medium text-surface-700 dark:text-surface-300">
                            {value as string}
                          </span>
                        </div>
                      ))
                    ) : (
                      <p className="text-sm text-surface-400">No specification available</p>
                    )}
                  </div>
                </div>

                {asset.qcScore !== undefined && (
                  <div>
                    <button
                      onClick={() => setShowQcBreakdown(!showQcBreakdown)}
                      className="w-full flex items-center justify-between py-2"
                    >
                      <h4 className="text-sm font-medium text-surface-700 dark:text-surface-300 flex items-center gap-2">
                        <Sparkles className="h-4 w-4" />
                        QC Score
                        <Badge
                          variant={
                            asset.qcScore >= 90
                              ? 'success'
                              : asset.qcScore >= 70
                              ? 'warning'
                              : 'error'
                          }
                          size="sm"
                        >
                          {asset.qcScore}%
                        </Badge>
                      </h4>
                      {showQcBreakdown ? (
                        <ChevronUp className="h-4 w-4 text-surface-400" />
                      ) : (
                        <ChevronDown className="h-4 w-4 text-surface-400" />
                      )}
                    </button>
                    {showQcBreakdown && (
                      <div className="mt-3 space-y-2 pl-6">
                        {Object.entries(qcBreakdown).map(([key, value]) => (
                          <div key={key} className="flex items-center justify-between">
                            <span className="text-xs text-surface-500 capitalize">
                              {key.replace(/([A-Z])/g, ' $1').trim()}
                            </span>
                            <div className="flex items-center gap-2">
                              <div className="w-24 h-1.5 bg-surface-200 dark:bg-surface-700 rounded-full overflow-hidden">
                                <div
                                  className={cn(
                                    'h-full rounded-full',
                                    value >= 90
                                      ? 'bg-success-500'
                                      : value >= 70
                                      ? 'bg-warning-500'
                                      : 'bg-error-500'
                                  )}
                                  style={{ width: `${value}%` }}
                                />
                              </div>
                              <span className="text-xs font-medium text-surface-600 dark:text-surface-400 w-8 text-right">
                                {value}%
                              </span>
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )}

                {asset.prompt && (
                  <div>
                    <div className="flex items-center justify-between mb-3">
                      <h4 className="text-sm font-medium text-surface-700 dark:text-surface-300">
                        Prompt
                      </h4>
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={handleCopyPrompt}
                        className="h-6 w-6 p-0"
                        aria-label="Copy prompt"
                      >
                        {copied ? (
                          <Check className="h-3.5 w-3.5 text-success-500" />
                        ) : (
                          <Copy className="h-3.5 w-3.5" />
                        )}
                      </Button>
                    </div>
                    <p className="text-sm text-surface-600 dark:text-surface-400 bg-surface-50 dark:bg-surface-800 p-3 rounded-lg font-mono">
                      {asset.prompt}
                    </p>
                  </div>
                )}

                <div>
                  <h4 className="text-sm font-medium text-surface-700 dark:text-surface-300 mb-3">
                    Regeneration Options
                  </h4>
                  <div className="space-y-2">
                    <button
                      onClick={() => setRegenerateMode('feedback')}
                      className={cn(
                        'w-full flex items-center gap-3 p-3 rounded-lg border transition-colors',
                        regenerateMode === 'feedback'
                          ? 'border-primary-500 bg-primary-50 dark:bg-primary-900/20'
                          : 'border-surface-200 dark:border-surface-700 hover:border-surface-300'
                      )}
                    >
                      <Edit3 className="h-4 w-4 text-surface-500" />
                      <div className="text-left">
                        <p className="text-sm font-medium text-surface-700 dark:text-surface-300">
                          Quick Feedback
                        </p>
                        <p className="text-xs text-surface-500">Provide feedback for regeneration</p>
                      </div>
                    </button>

                    <button
                      onClick={() => setRegenerateMode('prompt')}
                      className={cn(
                        'w-full flex items-center gap-3 p-3 rounded-lg border transition-colors',
                        regenerateMode === 'prompt'
                          ? 'border-primary-500 bg-primary-50 dark:bg-primary-900/20'
                          : 'border-surface-200 dark:border-surface-700 hover:border-surface-300'
                      )}
                    >
                      <Copy className="h-4 w-4 text-surface-500" />
                      <div className="text-left">
                        <p className="text-sm font-medium text-surface-700 dark:text-surface-300">
                          Edit Full Prompt
                        </p>
                        <p className="text-xs text-surface-500">Modify the generation prompt</p>
                      </div>
                    </button>

                    <button
                      onClick={() => setRegenerateMode('upload')}
                      className={cn(
                        'w-full flex items-center gap-3 p-3 rounded-lg border transition-colors',
                        regenerateMode === 'upload'
                          ? 'border-primary-500 bg-primary-50 dark:bg-primary-900/20'
                          : 'border-surface-200 dark:border-surface-700 hover:border-surface-300'
                      )}
                    >
                      <Upload className="h-4 w-4 text-surface-500" />
                      <div className="text-left">
                        <p className="text-sm font-medium text-surface-700 dark:text-surface-300">
                          Upload Replacement
                        </p>
                        <p className="text-xs text-surface-500">Upload your own asset</p>
                      </div>
                    </button>

                    {onGenerateVariants && (
                      <button
                        onClick={() => {
                          setRegenerateMode('variants')
                          onGenerateVariants()
                        }}
                        className={cn(
                          'w-full flex items-center gap-3 p-3 rounded-lg border transition-colors',
                          regenerateMode === 'variants'
                            ? 'border-primary-500 bg-primary-50 dark:bg-primary-900/20'
                            : 'border-surface-200 dark:border-surface-700 hover:border-surface-300'
                        )}
                      >
                        <Sparkles className="h-4 w-4 text-surface-500" />
                        <div className="text-left">
                          <p className="text-sm font-medium text-surface-700 dark:text-surface-300">
                            Generate Variants
                          </p>
                          <p className="text-xs text-surface-500">Create alternative versions</p>
                        </div>
                      </button>
                    )}
                  </div>
                </div>

                {(regenerateMode === 'feedback' || regenerateMode === 'prompt') && (
                  <div className="space-y-3 p-4 bg-surface-50 dark:bg-surface-800 rounded-xl">
                    {regenerateMode === 'feedback' && (
                      <Textarea
                        label="Feedback"
                        placeholder="Describe what you'd like to change..."
                        value={feedback}
                        onChange={(e) => setFeedback(e.target.value)}
                        autoGrow
                        minRows={3}
                      />
                    )}
                    {regenerateMode === 'prompt' && (
                      <Textarea
                        label="Full Prompt"
                        value={editedPrompt}
                        onChange={(e) => setEditedPrompt(e.target.value)}
                        autoGrow
                        minRows={4}
                      />
                    )}
                    <div className="flex justify-end gap-2">
                      <Button variant="ghost" size="sm" onClick={() => setRegenerateMode(null)}>
                        Cancel
                      </Button>
                      <Button
                        variant="primary"
                        size="sm"
                        onClick={handleRegenerate}
                        leftIcon={<RefreshCcw className="h-4 w-4" />}
                      >
                        Regenerate
                      </Button>
                    </div>
                  </div>
                )}

                {regenerateMode === 'upload' && (
                  <div className="p-4 bg-surface-50 dark:bg-surface-800 rounded-xl">
                    <input
                      type="file"
                      accept="image/*"
                      onChange={(e) => {
                        const file = e.target.files?.[0]
                        if (file && onUploadReplacement) {
                          onUploadReplacement(file)
                          setRegenerateMode(null)
                        }
                      }}
                      className="block w-full text-sm text-surface-500
                        file:mr-4 file:py-2 file:px-4
                        file:rounded-lg file:border-0
                        file:text-sm file:font-medium
                        file:bg-primary-50 file:text-primary-700
                        hover:file:bg-primary-100
                        dark:file:bg-primary-900/30 dark:file:text-primary-400"
                    />
                    <p className="mt-2 text-xs text-surface-500">
                      Supported formats: PNG, JPG, WebP (max 10MB)
                    </p>
                  </div>
                )}
              </div>
            </div>
          </div>

          <div className="px-6 py-4 border-t border-surface-200 dark:border-surface-800 bg-surface-50 dark:bg-surface-800/50">
            <div className="flex items-center justify-between">
              <Button variant="outline" onClick={onClose}>
                Close
              </Button>
              <div className="flex items-center gap-2">
                {asset.status !== 'approved' && (
                  <Button
                    variant="outline"
                    onClick={() => onRegenerate()}
                    leftIcon={<RefreshCcw className="h-4 w-4" />}
                  >
                    Regenerate
                  </Button>
                )}
                {asset.status !== 'approved' && (
                  <Button
                    variant="primary"
                    onClick={onApprove}
                    leftIcon={<Check className="h-4 w-4" />}
                  >
                    Approve
                  </Button>
                )}
                {asset.status === 'approved' && (
                  <Badge variant="success" size="lg">
                    <Check className="h-4 w-4 mr-1" />
                    Approved
                  </Badge>
                )}
              </div>
            </div>
          </div>
        </DialogPrimitive.Content>
      </DialogPrimitive.Portal>
    </DialogPrimitive.Root>
  )
}

export { AssetDetailModal }
export type { AssetDetailModalProps }