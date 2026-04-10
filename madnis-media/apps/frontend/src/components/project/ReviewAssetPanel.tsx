import React from 'react'
import { Badge } from '@/components/ui/Badge'
import type { AssetDetails } from '@/components/pipeline'
import { Image } from 'lucide-react'
import { statusVariant } from '@/lib/statusVariant'

const StatusBadge: React.FC<{ status: string }> = ({ status }) => (
  <Badge variant={statusVariant(status)}>{status}</Badge>
)

/* ------------------------------------------------------------------ */
/*  AssetCard                                                         */
/* ------------------------------------------------------------------ */

export interface AssetCardProps {
  asset: AssetDetails
  isSelected: boolean
  onSelect: () => void
}

export const AssetCard: React.FC<AssetCardProps> = ({ asset, isSelected, onSelect }) => {
  return (
    <button
      type="button"
      onClick={onSelect}
      className={`overflow-hidden rounded-2xl border text-left transition-all ${
        isSelected
          ? 'border-primary-500 shadow-md'
          : 'border-surface-200 hover:border-surface-300 dark:border-surface-800 dark:hover:border-surface-700'
      }`}
    >
      <div className="relative aspect-video bg-surface-100 dark:bg-surface-800">
        {asset.thumbnail || asset.fileUrl ? (
          <img src={asset.thumbnail || asset.fileUrl} alt={asset.name} className="h-full w-full object-cover" />
        ) : (
          <div className="flex h-full items-center justify-center">
            <Image className="h-8 w-8 text-surface-400 dark:text-surface-600" />
          </div>
        )}
        <div className="absolute right-2 top-2">
          <StatusBadge status={asset.status} />
        </div>
      </div>
      <div className="space-y-1 p-3">
        <div className="truncate font-medium text-surface-800 dark:text-surface-200">{asset.name}</div>
        <div className="text-sm capitalize text-surface-500 dark:text-surface-400">{asset.type.replace(/_/g, ' ')}</div>
        {asset.prompt.positive && (
          <div className="line-clamp-2 text-xs text-surface-500 dark:text-surface-400">{asset.prompt.positive}</div>
        )}
      </div>
    </button>
  )
}

/* ------------------------------------------------------------------ */
/*  ReviewAssetPanel                                                  */
/* ------------------------------------------------------------------ */

export interface ReviewAssetPanelProps {
  assets: AssetDetails[]
  selectedId?: string
  onSelect: (assetId: string) => void
}

export const ReviewAssetPanel: React.FC<ReviewAssetPanelProps> = ({ assets, selectedId, onSelect }) => {
  return (
    <div className="p-6 grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
      {assets.map((asset) => (
        <AssetCard
          key={asset.id}
          asset={asset}
          isSelected={selectedId === asset.id}
          onSelect={() => onSelect(asset.id)}
        />
      ))}
    </div>
  )
}
