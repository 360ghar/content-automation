import React from 'react'
import { cn } from '../../../lib/utils'
import { Badge } from '../../ui/Badge'
import { Button } from '../../ui/Button'
import { Image, Video, Music, FileText, Eye, Star } from 'lucide-react'
import type { AssetType } from '../../../types'

interface AssetPreviewProps {
  id: string
  name: string
  type: AssetType
  thumbnailUrl?: string
  qcScore?: number
  onViewDetails?: () => void
  className?: string
}

const AssetPreview: React.FC<AssetPreviewProps> = ({
  id,
  name,
  type,
  thumbnailUrl,
  qcScore,
  onViewDetails,
  className,
}) => {
  const typeIcons = {
    image: Image,
    video: Video,
    audio: Music,
    script: FileText,
    thumbnail: Image,
  }

  const typeLabels = {
    image: 'Image',
    video: 'Video',
    audio: 'Audio',
    script: 'Script',
    thumbnail: 'Thumbnail',
  }

  const Icon = typeIcons[type] || FileText
  const label = typeLabels[type] || 'Asset'

  return (
    <div
      className={cn(
        'flex items-start gap-3 p-3 bg-white dark:bg-surface-900 border border-surface-200 dark:border-surface-700 rounded-lg',
        'hover:border-surface-300 dark:hover:border-surface-600 transition-colors',
        className
      )}
    >
      <div className="shrink-0 w-16 h-16 rounded-lg overflow-hidden bg-surface-100 dark:bg-surface-800 flex items-center justify-center">
        {thumbnailUrl ? (
          <img src={thumbnailUrl} alt={name} className="w-full h-full object-cover" />
        ) : (
          <Icon className="h-6 w-6 text-surface-400 dark:text-surface-500" />
        )}
      </div>

      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-2">
          <h4 className="text-sm font-medium text-surface-900 dark:text-surface-100 truncate">
            {name}
          </h4>
          <Badge variant="default" size="sm">
            {label}
          </Badge>
        </div>

        <div className="flex items-center gap-2 mt-1">
          {qcScore !== undefined && (
            <div className="flex items-center gap-1">
              <Star className="h-3 w-3 text-warning-500" />
              <span className={cn(
                'text-xs font-medium',
                qcScore >= 80 ? 'text-success-600 dark:text-success-400' :
                qcScore >= 60 ? 'text-warning-600 dark:text-warning-400' :
                'text-error-600 dark:text-error-400'
              )}>
                {qcScore}%
              </span>
            </div>
          )}
          <span className="text-xs text-surface-400 dark:text-surface-500">
            ID: {id.slice(0, 8)}
          </span>
        </div>
      </div>

      <Button
        variant="ghost"
        size="sm"
        onClick={onViewDetails}
        className="shrink-0"
        leftIcon={<Eye className="h-4 w-4" />}
      >
        View
      </Button>
    </div>
  )
}

export { AssetPreview }
export type { AssetPreviewProps }