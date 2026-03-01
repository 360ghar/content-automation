import React, { useState } from 'react'
import { Shot } from './types'
import { Modal, ModalBody, ModalFooter } from '../ui/Modal'
import { Badge } from '../ui/Badge'
import { Button } from '../ui/Button'
import { ProgressBar } from '../ui/ProgressBar'
import { Copy, Check, Download } from 'lucide-react'

interface ShotDetailModalProps {
  shot: Shot | null
  open: boolean
  onClose: () => void
  onRegenerate?: (shot: Shot) => void
  onEditPrompt?: (shot: Shot) => void
}

const ShotDetailModal: React.FC<ShotDetailModalProps> = ({
  shot,
  open,
  onClose,
  onRegenerate,
  onEditPrompt,
}) => {
  const [copied, setCopied] = useState(false)

  if (!shot) return null

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(shot.prompt)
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

  const statusConfig = {
    complete: { label: 'Complete', variant: 'success' as const },
    generating: { label: 'Generating', variant: 'info' as const },
    pending: { label: 'Pending', variant: 'default' as const },
    warning: { label: 'Warning', variant: 'warning' as const },
    failed: { label: 'Failed', variant: 'error' as const },
  }

  const config = statusConfig[shot.status]

  return (
    <Modal open={open} onClose={onClose} size="xl" title={`Shot #${shot.number}`}>
      <ModalBody>
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div>
            <div className="flex items-center justify-between mb-2">
              <h4 className="text-sm font-medium text-surface-500 dark:text-surface-400">Preview</h4>
              {shot.videoUrl && (
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => handleDownload(shot.videoUrl!, `shot_${shot.number}_video.mp4`)}
                  leftIcon={<Download className="h-3.5 w-3.5" />}
                >
                  Download Video
                </Button>
              )}
            </div>
            <div className="aspect-video rounded-lg overflow-hidden bg-surface-100 dark:bg-surface-800">
              {shot.videoUrl ? (
                <video
                  src={shot.videoUrl}
                  className="w-full h-full object-cover"
                  controls
                />
              ) : shot.thumbnail ? (
                <img
                  src={shot.thumbnail}
                  alt={`Shot ${shot.number}`}
                  className="w-full h-full object-cover"
                />
              ) : (
                <div className="w-full h-full flex items-center justify-center">
                  <span className="text-surface-400 dark:text-surface-500">No preview available</span>
                </div>
              )}
            </div>

            {shot.frameUrl && (
              <div className="mt-3">
                <div className="flex items-center justify-between mb-2">
                  <h4 className="text-sm font-medium text-surface-500 dark:text-surface-400">Frame</h4>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => handleDownload(shot.frameUrl!, `shot_${shot.number}_frame.png`)}
                    leftIcon={<Download className="h-3.5 w-3.5" />}
                  >
                    Download Frame
                  </Button>
                </div>
                <div className="aspect-video rounded-lg overflow-hidden bg-surface-100 dark:bg-surface-800">
                  <img
                    src={shot.frameUrl}
                    alt={`Frame ${shot.number}`}
                    className="w-full h-full object-cover"
                  />
                </div>
              </div>
            )}
          </div>

          <div className="space-y-4">
            <div>
              <h4 className="text-sm font-medium text-surface-500 dark:text-surface-400 mb-2">Details</h4>
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-sm text-surface-600 dark:text-surface-400">Status</span>
                  <Badge variant={config.variant}>{config.label}</Badge>
                </div>
                {shot.duration && (
                  <div className="flex items-center justify-between">
                    <span className="text-sm text-surface-600 dark:text-surface-400">Duration</span>
                    <span className="text-sm font-medium text-surface-700 dark:text-surface-300">{shot.duration}s</span>
                  </div>
                )}
                {shot.qcScore !== undefined && (
                  <div className="flex items-center justify-between">
                    <span className="text-sm text-surface-600 dark:text-surface-400">QC Score</span>
                    <div className="flex items-center gap-2">
                      <span className="text-sm font-medium text-surface-700 dark:text-surface-300">{shot.qcScore}%</span>
                      <ProgressBar
                        value={shot.qcScore}
                        variant={shot.qcScore >= 90 ? 'success' : shot.qcScore >= 70 ? 'warning' : 'error'}
                        size="sm"
                        className="w-20"
                      />
                    </div>
                  </div>
                )}
              </div>
            </div>

            <div>
              <h4 className="text-sm font-medium text-surface-500 dark:text-surface-400 mb-2">Motion Description</h4>
              <p className="text-sm text-surface-700 dark:text-surface-300 bg-surface-50 dark:bg-surface-800 p-3 rounded-lg">
                {shot.motionDescription || 'No motion description available'}
              </p>
            </div>

            <div>
              <div className="flex items-center justify-between mb-2">
                <h4 className="text-sm font-medium text-surface-500 dark:text-surface-400">Prompt</h4>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={handleCopy}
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
              <p className="text-sm text-surface-700 dark:text-surface-300 bg-surface-50 dark:bg-surface-800 p-3 rounded-lg font-mono">
                {shot.prompt}
              </p>
            </div>

            {shot.status === 'failed' && (
              <div className="p-3 bg-error-50 dark:bg-error-900/30 border border-error-200 dark:border-error-800 rounded-lg">
                <p className="text-sm text-error-700 dark:text-error-400">
                  Generation failed. You can try regenerating this shot.
                </p>
              </div>
            )}
          </div>
        </div>
      </ModalBody>
      <ModalFooter>
        <Button variant="ghost" onClick={onClose}>
          Close
        </Button>
        <Button variant="outline" onClick={() => onEditPrompt?.(shot)}>
          Edit Prompt
        </Button>
        <Button
          variant="primary"
          onClick={() => onRegenerate?.(shot)}
          leftIcon={
            <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
            </svg>
          }
        >
          Regenerate
        </Button>
      </ModalFooter>
    </Modal>
  )
}

export { ShotDetailModal }
