import React, { useState } from 'react'
import { Modal, ModalBody, ModalFooter } from '../ui/Modal'
import { Button } from '../ui/Button'
import { Select } from '../ui/Select'
import { exportService, type ExportFormat, type ExportQuality } from '../../services'
import ExportProgress from './ExportProgress'
import ExportComplete from './ExportComplete'

interface ExportModalProps {
  open: boolean
  onClose: () => void
  projectId: string
  projectName: string
  onComplete?: (exportId: string) => void
}

type ExportStep = 'config' | 'processing' | 'complete'

const formatOptions = [
  { value: 'mp4', label: 'MP4 (H.264)' },
  { value: 'webm', label: 'WebM (VP9)' },
  { value: 'prores', label: 'ProRes 422' },
]

const qualityOptions = [
  { value: '1080p', label: '1080p (Full HD)' },
  { value: '2k', label: '2K (QHD)' },
  { value: '4k', label: '4K (Ultra HD)' },
]

const ExportModal: React.FC<ExportModalProps> = ({
  open,
  onClose,
  projectId,
  projectName,
  onComplete,
}) => {
  const [step, setStep] = useState<ExportStep>('config')
  const [format, setFormat] = useState<ExportFormat>('mp4')
  const [quality, setQuality] = useState<ExportQuality>('1080p')
  const [exportId, setExportId] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [downloadUrl, setDownloadUrl] = useState<string | null>(null)

  const handleStartExport = async () => {
    setError(null)
    try {
      const response = await exportService.startExport(projectId, {
        format,
        quality,
      })
      setExportId(response.id)
      setStep('processing')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to start export')
    }
  }

  const handleExportComplete = (url: string) => {
    setDownloadUrl(url)
    setStep('complete')
    if (exportId && onComplete) {
      onComplete(exportId)
    }
  }

  const handleExportError = (errorMessage: string) => {
    setError(errorMessage)
    setStep('config')
  }

  const handleCancel = () => {
    setStep('config')
    setExportId(null)
    setError(null)
    onClose()
  }

  const handleRequestChanges = () => {
    setStep('config')
    setExportId(null)
    setDownloadUrl(null)
  }

  const handleDownload = async () => {
    if (!exportId) return
    try {
      const response = await exportService.downloadExport(exportId)
      const anchor = document.createElement('a')
      anchor.href = response.download_url
      anchor.download = ''
      anchor.target = '_blank'
      anchor.rel = 'noopener noreferrer'
      document.body.appendChild(anchor)
      anchor.click()
      document.body.removeChild(anchor)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to get download link')
    }
  }

  const renderContent = () => {
    switch (step) {
      case 'config':
        return (
          <>
            <ModalBody>
              <div className="space-y-6">
                <div className="p-4 bg-surface-50 dark:bg-surface-800 rounded-xl">
                  <p className="text-sm text-surface-600 dark:text-surface-400">
                    Exporting project
                  </p>
                  <p className="font-medium text-surface-900 dark:text-surface-100 mt-1">
                    {projectName}
                  </p>
                </div>

                <Select
                  label="Format"
                  options={formatOptions}
                  value={format}
                  onChange={(e) => setFormat(e.target.value as ExportFormat)}
                  hint="Choose the video format for your export"
                />

                <Select
                  label="Quality"
                  options={qualityOptions}
                  value={quality}
                  onChange={(e) => setQuality(e.target.value as ExportQuality)}
                  hint="Higher quality results in larger file sizes"
                />

                {error && (
                  <div className="p-3 bg-error-50 dark:bg-error-900/20 border border-error-200 dark:border-error-800 rounded-lg">
                    <p className="text-sm text-error-600 dark:text-error-400">{error}</p>
                  </div>
                )}
              </div>
            </ModalBody>
            <ModalFooter>
              <Button variant="ghost" onClick={onClose}>
                Cancel
              </Button>
              <Button variant="primary" onClick={handleStartExport}>
                Start Export
              </Button>
            </ModalFooter>
          </>
        )

      case 'processing':
        return (
          <ModalBody>
            {exportId && (
              <ExportProgress
                exportId={exportId}
                onComplete={handleExportComplete}
                onError={handleExportError}
                onCancel={handleCancel}
              />
            )}
          </ModalBody>
        )

      case 'complete':
        return (
          <ExportComplete
            projectName={projectName}
            downloadUrl={downloadUrl}
            onDownload={handleDownload}
            onRequestChanges={handleRequestChanges}
            onClose={onClose}
          />
        )
    }
  }

  return (
    <Modal
      open={open}
      onClose={step === 'processing' ? () => {} : onClose}
      title={step === 'complete' ? 'Export Complete' : 'Export Video'}
      size="md"
      showClose={step !== 'processing'}
    >
      {renderContent()}
    </Modal>
  )
}

export default ExportModal
