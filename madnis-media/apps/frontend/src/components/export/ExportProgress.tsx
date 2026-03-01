import React, { useEffect, useState, useRef } from 'react'
import { ProgressBar } from '../ui/ProgressBar'
import { Button } from '../ui/Button'
import { exportService } from '../../services'

interface ExportProgressProps {
  exportId: string
  onComplete: (downloadUrl: string) => void
  onError: (error: string) => void
  onCancel: () => void
}

interface ExportStatus {
  progress: number
  status: 'pending' | 'processing' | 'completed' | 'failed'
  estimated_time_remaining?: number
  download_url?: string
  error_message?: string
}

const ExportProgress: React.FC<ExportProgressProps> = ({
  exportId,
  onComplete,
  onError,
  onCancel,
}) => {
  const [status, setStatus] = useState<ExportStatus>({
    progress: 0,
    status: 'pending',
  })
  const [elapsedTime, setElapsedTime] = useState(0)
  const startTimeRef = useRef<number>(Date.now())
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null)
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null)

  useEffect(() => {
    startTimeRef.current = Date.now()

    const pollStatus = async () => {
      try {
        const response = await exportService.getExportStatus(exportId)
        setStatus({
          progress: response.progress,
          status: response.status,
          estimated_time_remaining: response.estimated_time_remaining,
          download_url: response.download_url,
          error_message: response.error_message,
        })

        if (response.status === 'completed' && response.download_url) {
          onComplete(response.download_url)
        } else if (response.status === 'failed') {
          onError(response.error_message || 'Export failed')
        }
      } catch (err) {
        onError(err instanceof Error ? err.message : 'Failed to check export status')
      }
    }

    pollStatus()
    pollRef.current = setInterval(pollStatus, 2000)

    intervalRef.current = setInterval(() => {
      setElapsedTime(Math.floor((Date.now() - startTimeRef.current) / 1000))
    }, 1000)

    return () => {
      if (pollRef.current) clearInterval(pollRef.current)
      if (intervalRef.current) clearInterval(intervalRef.current)
    }
  }, [exportId, onComplete, onError])

  const formatTime = (seconds: number): string => {
    const mins = Math.floor(seconds / 60)
    const secs = seconds % 60
    return `${mins}:${secs.toString().padStart(2, '0')}`
  }

  const getEstimatedTime = (): string | null => {
    if (!status.estimated_time_remaining) return null
    return formatTime(status.estimated_time_remaining)
  }

  const getPhaseText = (): string => {
    if (status.progress < 10) return 'Preparing assets...'
    if (status.progress < 30) return 'Processing video frames...'
    if (status.progress < 50) return 'Applying effects...'
    if (status.progress < 70) return 'Encoding audio...'
    if (status.progress < 90) return 'Finalizing export...'
    return 'Almost done...'
  }

  return (
    <div className="space-y-6 py-4">
      <div className="text-center">
        <div className="inline-flex items-center justify-center w-16 h-16 rounded-full bg-primary-100 dark:bg-primary-900/30 mb-4">
          <svg
            className="w-8 h-8 text-primary-600 dark:text-primary-400 animate-spin"
            fill="none"
            viewBox="0 0 24 24"
          >
            <circle
              className="opacity-25"
              cx="12"
              cy="12"
              r="10"
              stroke="currentColor"
              strokeWidth="4"
            />
            <path
              className="opacity-75"
              fill="currentColor"
              d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"
            />
          </svg>
        </div>
        <h3 className="text-lg font-semibold text-surface-900 dark:text-surface-100">
          Exporting Video
        </h3>
        <p className="text-sm text-surface-500 dark:text-surface-400 mt-1">
          {getPhaseText()}
        </p>
      </div>

      <div className="space-y-3">
        <ProgressBar
          value={status.progress}
          showValue
          size="lg"
          variant="primary"
        />

        <div className="flex justify-between text-sm">
          <span className="text-surface-500 dark:text-surface-400">
            Elapsed: {formatTime(elapsedTime)}
          </span>
          {getEstimatedTime() && (
            <span className="text-surface-500 dark:text-surface-400">
              Est. remaining: {getEstimatedTime()}
            </span>
          )}
        </div>
      </div>

      <div className="pt-4 border-t border-surface-200 dark:border-surface-700">
        <Button
          variant="outline"
          fullWidth
          onClick={onCancel}
        >
          Cancel Export
        </Button>
      </div>
    </div>
  )
}

export default ExportProgress