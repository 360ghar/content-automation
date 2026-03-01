import { useState } from 'react'
import { Button } from '../ui/Button'

interface ExportCompleteProps {
  projectName: string
  downloadUrl: string | null
  onDownload: () => void
  onRequestChanges: () => void
  onClose: () => void
}

const ExportComplete: React.FC<ExportCompleteProps> = ({
  projectName,
  downloadUrl,
  onDownload,
  onRequestChanges,
  onClose,
}) => {
  const [copied, setCopied] = useState(false)

  const handleCopyLink = () => {
    if (downloadUrl) {
      navigator.clipboard.writeText(downloadUrl)
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    }
  }

  return (
    <div className="space-y-6 py-4">
      <div className="text-center">
        <div className="inline-flex items-center justify-center w-16 h-16 rounded-full bg-success-100 dark:bg-success-900/30 mb-4">
          <svg
            className="w-8 h-8 text-success-600 dark:text-success-400"
            fill="none"
            viewBox="0 0 24 24"
            stroke="currentColor"
          >
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth={2}
              d="M5 13l4 4L19 7"
            />
          </svg>
        </div>
        <h3 className="text-lg font-semibold text-surface-900 dark:text-surface-100">
          Export Complete!
        </h3>
        <p className="text-sm text-surface-500 dark:text-surface-400 mt-1">
          Your video "{projectName}" is ready to download
        </p>
      </div>

      <div className="relative aspect-video bg-surface-100 dark:bg-surface-800 rounded-xl overflow-hidden">
        {downloadUrl ? (
          <video
            src={downloadUrl}
            className="w-full h-full object-cover"
            muted
            playsInline
          />
        ) : (
          <div className="absolute inset-0 flex items-center justify-center">
            <div className="text-center">
              <svg
                className="w-12 h-12 text-surface-400 mx-auto mb-2"
                fill="none"
                viewBox="0 0 24 24"
                stroke="currentColor"
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth={1.5}
                  d="M15 10l4.553-2.276A1 1 0 0121 8.618v6.764a1 1 0 01-1.447.894L15 14M5 18h8a2 2 0 002-2V8a2 2 0 00-2-2H5a2 2 0 00-2 2v8a2 2 0 002 2z"
                />
              </svg>
              <p className="text-sm text-surface-500 dark:text-surface-400">
                Video preview
              </p>
            </div>
          </div>
        )}
        <div className="absolute bottom-2 right-2 px-2 py-1 bg-black/60 backdrop-blur-sm rounded text-xs text-white">
          Preview
        </div>
      </div>

      <div className="space-y-3">
        <Button
          variant="primary"
          fullWidth
          onClick={onDownload}
          leftIcon={
            <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth={2}
                d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4"
              />
            </svg>
          }
        >
          Download Video
        </Button>

        {downloadUrl && (
          <Button
            variant="outline"
            fullWidth
            onClick={handleCopyLink}
            leftIcon={
              copied ? (
                <svg className="w-4 h-4 text-success-500" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                </svg>
              ) : (
                <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    strokeWidth={2}
                    d="M8.684 13.342C8.886 12.938 9 12.482 9 12c0-.482-.114-.938-.316-1.342m0 2.684a3 3 0 110-2.684m0 2.684l6.632 3.316m-6.632-6l6.632-3.316m0 0a3 3 0 105.367-2.684 3 3 0 00-5.367 2.684zm0 9.316a3 3 0 105.368 2.684 3 3 0 00-5.368-2.684z"
                  />
                </svg>
              )
            }
          >
            {copied ? 'Link Copied!' : 'Copy Share Link'}
          </Button>
        )}
      </div>

      <div className="pt-4 border-t border-surface-200 dark:border-surface-700 flex gap-3">
        <Button
          variant="ghost"
          onClick={onRequestChanges}
          className="flex-1"
        >
          Request Changes
        </Button>
        <Button
          variant="secondary"
          onClick={onClose}
          className="flex-1"
        >
          Done
        </Button>
      </div>
    </div>
  )
}

export default ExportComplete