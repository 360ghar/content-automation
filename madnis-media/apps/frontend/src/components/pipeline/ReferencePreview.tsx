import React from 'react'
import { cn } from '../../lib/utils'
import { Asset } from './types'

interface ReferencePreviewProps {
  characters: Asset[]
  locations: Asset[]
  onAssetClick?: (asset: Asset) => void
  className?: string
  compact?: boolean
}

const ReferencePreview: React.FC<ReferencePreviewProps> = ({
  characters,
  locations,
  onAssetClick,
  className,
  compact = false,
}) => {
  return (
    <div className={cn('space-y-4', className)}>
      <div>
        <h4 className={cn(
          'font-medium text-surface-500 uppercase tracking-wide mb-2',
          compact ? 'text-[10px]' : 'text-xs'
        )}>
          Characters
        </h4>
        <div className="flex gap-2 overflow-x-auto pb-2">
          {characters.length > 0 ? (
            characters.map((asset) => (
              <button
                key={asset.id}
                onClick={() => onAssetClick?.(asset)}
                className={cn(
                  'flex-shrink-0 rounded-lg overflow-hidden border-2 border-surface-200 dark:border-surface-700 hover:border-primary-300 transition-colors focus:outline-none focus:ring-2 focus:ring-primary-500',
                  compact ? 'w-12 h-12' : 'w-16 h-16'
                )}
              >
                <img
                  src={asset.thumbnail}
                  alt={asset.name}
                  className="w-full h-full object-cover"
                />
              </button>
            ))
          ) : (
            <div className={cn('text-surface-400 dark:text-surface-500', compact ? 'text-xs' : 'text-sm')}>
              No characters yet
            </div>
          )}
        </div>
      </div>

      <div>
        <h4 className={cn(
          'font-medium text-surface-500 uppercase tracking-wide mb-2',
          compact ? 'text-[10px]' : 'text-xs'
        )}>
          Locations
        </h4>
        <div className="flex gap-2 overflow-x-auto pb-2">
          {locations.length > 0 ? (
            locations.map((asset) => (
              <button
                key={asset.id}
                onClick={() => onAssetClick?.(asset)}
                className={cn(
                  'flex-shrink-0 rounded-lg overflow-hidden border-2 border-surface-200 dark:border-surface-700 hover:border-primary-300 transition-colors focus:outline-none focus:ring-2 focus:ring-primary-500',
                  compact ? 'w-14 h-10' : 'w-20 h-12'
                )}
              >
                <img
                  src={asset.thumbnail}
                  alt={asset.name}
                  className="w-full h-full object-cover"
                />
              </button>
            ))
          ) : (
            <div className={cn('text-surface-400 dark:text-surface-500', compact ? 'text-xs' : 'text-sm')}>
              No locations yet
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

export { ReferencePreview }
