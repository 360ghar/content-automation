import React from 'react'
import { cn } from '../../lib/utils'
import { Card, CardBody } from '../ui/Card'
import { ProgressBar } from '../ui/ProgressBar'
import {
  Image,
  Video,
  Music,
  Eye,
  Loader2,
  Sparkles,
  Clapperboard,
  FileText,
  Wand2,
} from 'lucide-react'
import type { CurrentOperation } from '../../types'

interface CurrentOperationCardProps {
  operation: CurrentOperation
  thumbnailUrl?: string
  className?: string
}

const typeConfig = {
  asset: { icon: <Sparkles className="h-5 w-5" />, label: 'Asset' },
  frame: { icon: <Image className="h-5 w-5" />, label: 'Frame' },
  video: { icon: <Video className="h-5 w-5" />, label: 'Video' },
  audio: { icon: <Music className="h-5 w-5" />, label: 'Audio' },
  qc: { icon: <Eye className="h-5 w-5" />, label: 'QC' },
  script: { icon: <FileText className="h-5 w-5" />, label: 'Script' },
  shot_prompt: { icon: <Clapperboard className="h-5 w-5" />, label: 'Shot Prompt' },
  assembly: { icon: <Wand2 className="h-5 w-5" />, label: 'Assembly' },
}

export const CurrentOperationCard: React.FC<CurrentOperationCardProps> = ({
  operation,
  thumbnailUrl,
  className,
}) => {
  const config = typeConfig[operation.type] || typeConfig.asset
  const resolvedThumbnail = thumbnailUrl || operation.thumbnailUrl

  return (
    <Card className={cn('border-l-4 border-l-primary-500', className)}>
      <CardBody className="py-3">
        <div className="flex items-start gap-3">
          {/* Thumbnail or icon */}
          <div className="flex-shrink-0">
            {resolvedThumbnail ? (
              <div className="w-16 h-12 rounded-md overflow-hidden bg-surface-200 dark:bg-surface-700">
                <img
                  src={resolvedThumbnail}
                  alt="Current"
                  className="w-full h-full object-cover"
                />
              </div>
            ) : (
              <div className="w-12 h-12 rounded-md bg-primary-100 dark:bg-primary-900/30 flex items-center justify-center">
                {config.icon}
              </div>
            )}
          </div>

          {/* Content */}
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2 mb-1">
              <Loader2 className="h-4 w-4 animate-spin text-primary-500" />
              <span className="text-sm font-medium text-surface-900 dark:text-surface-100">
                Currently Generating
              </span>
            </div>

            <p className="text-sm text-surface-700 dark:text-surface-300 mb-2">
              {operation.label}
            </p>

            {(operation.streamText || operation.promptText) && (
              <p className="mb-2 line-clamp-4 text-xs text-surface-500 dark:text-surface-400">
                {operation.streamText || operation.promptText}
              </p>
            )}

            {/* Progress bar */}
            <div className="space-y-1">
              <ProgressBar
                value={operation.progress}
                max={100}
                className="h-2"
              />
              <p className="text-xs text-surface-500 dark:text-surface-400 text-right">
                {operation.progress}%
              </p>
            </div>
          </div>
        </div>
      </CardBody>
    </Card>
  )
}
