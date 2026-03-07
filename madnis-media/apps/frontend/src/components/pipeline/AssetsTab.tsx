import React from 'react'
import { cn } from '../../lib/utils'
import { Asset, AssetType } from './types'
import { Card } from '../ui/Card'
import { Badge } from '../ui/Badge'
import { Button } from '../ui/Button'
import { Skeleton } from '../ui/Skeleton'

interface AssetsTabProps {
  assets: Asset[]
  onViewDetails?: (asset: Asset) => void
  onEdit?: (asset: Asset) => void
  onRegenerate?: (asset: Asset) => void
  className?: string
}

const AssetsTab: React.FC<AssetsTabProps> = ({
  assets,
  onViewDetails,
  onEdit,
  onRegenerate,
  className,
}) => {
  const typeLabels: Record<AssetType, string> = {
    style_frame: 'Style Frames',
    character_ref: 'Character References',
    location_ref: 'Location References',
    start_frame: 'Start Frames',
  }

  const groupedAssets = assets.reduce((acc, asset) => {
    if (!acc[asset.type]) acc[asset.type] = []
    acc[asset.type].push(asset)
    return acc
  }, {} as Record<AssetType, Asset[]>)

  const typeOrder: AssetType[] = ['style_frame', 'character_ref', 'location_ref', 'start_frame']

  return (
    <div className={cn('space-y-6', className)}>
      {typeOrder.map((type) => {
        const typeAssets = groupedAssets[type] || []
        if (typeAssets.length === 0) return null

        return (
          <div key={type}>
            <h3 className="text-sm font-semibold text-surface-700 dark:text-surface-300 mb-3">
              {typeLabels[type]}
              <span className="ml-2 text-xs font-normal text-surface-400 dark:text-surface-500">
                ({typeAssets.length})
              </span>
            </h3>
            <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 gap-3">
              {typeAssets.map((asset) => (
                <Card
                  key={asset.id}
                  hover
                  clickable
                  onClick={() => onViewDetails?.(asset)}
                  className="p-2"
                >
                  <div className="aspect-video rounded-lg overflow-hidden mb-2 bg-surface-100 dark:bg-surface-800">
                    {asset.thumbnail ? (
                      <img
                        src={asset.thumbnail}
                        alt={asset.name}
                        className="w-full h-full object-cover"
                      />
                    ) : (
                      <div className="p-2">
                        <Skeleton variant="rectangular" height={110} className="w-full" />
                      </div>
                    )}
                  </div>
                  <div className="px-1">
                    <p className="text-sm font-medium text-surface-700 dark:text-surface-300 truncate">{asset.name}</p>
                    {(asset.streamText || asset.prompt) && (
                      <p className="mt-1 line-clamp-3 text-xs text-surface-500 dark:text-surface-400">
                        {asset.streamText || asset.prompt}
                      </p>
                    )}
                    <div className="flex items-center justify-between mt-1">
                      {asset.qcScore !== undefined && (
                        <Badge
                          variant={
                            asset.qcScore >= 90 ? 'success' :
                            asset.qcScore >= 70 ? 'warning' : 'error'
                          }
                          size="sm"
                        >
                          {asset.qcScore}%
                        </Badge>
                      )}
                      <Badge
                        variant={
                          asset.status === 'complete' ? 'success' :
                          asset.status === 'generating' ? 'info' :
                          asset.status === 'failed' ? 'error' : 'default'
                        }
                        size="sm"
                      >
                        {asset.status}
                      </Badge>
                    </div>
                    {!asset.isPlaceholder && (
                      <div className="flex gap-1 mt-2">
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={(e) => {
                            e.stopPropagation()
                            onEdit?.(asset)
                          }}
                          className="flex-1 text-xs"
                        >
                          Edit
                        </Button>
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={(e) => {
                            e.stopPropagation()
                            onRegenerate?.(asset)
                          }}
                          className="flex-1 text-xs"
                        >
                          Regen
                        </Button>
                      </div>
                    )}
                  </div>
                </Card>
              ))}
            </div>
          </div>
        )
      })}

      {assets.length === 0 && (
        <div className="text-center py-12">
          <p className="text-surface-500 dark:text-surface-400">No assets generated yet</p>
        </div>
      )}
    </div>
  )
}

export { AssetsTab }
