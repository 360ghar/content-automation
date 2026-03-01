import React, { useState } from 'react'
import { cn } from '../../lib/utils'
import { Badge } from '../ui/Badge'
import { Button } from '../ui/Button'
import { Spinner } from '../ui/Spinner'
import { AssetStatusBadge } from './AssetStatusBadge'
import { Check, RefreshCcw, Eye, Download } from 'lucide-react'

export type AssetStatus = 'pending' | 'approved' | 'generating' | 'failed'

export interface Asset {
  id: string
  name: string
  type: 'character' | 'location' | 'prop'
  thumbnail: string
  status: AssetStatus
  qcScore?: number
  prompt?: string
  specification?: Record<string, string>
  qcBreakdown?: {
    visualQuality: number
    styleConsistency: number
    technicalAccuracy: number
    creativeAlignment: number
  }
  variants?: string[]
}

interface AssetCardProps {
  asset: Asset
  onApprove?: () => void
  onRegenerate?: (feedback?: string) => void
  onViewDetails?: () => void
  selected?: boolean
  onSelect?: (selected: boolean) => void
  selectable?: boolean
  showActions?: boolean
  size?: 'sm' | 'md' | 'lg'
  className?: string
}

const AssetCard: React.FC<AssetCardProps> = ({
  asset,
  onApprove,
  onRegenerate,
  onViewDetails,
  selected = false,
  onSelect,
  selectable = true,
  showActions = true,
  size = 'md',
  className,
}) => {
  const [isHovered, setIsHovered] = useState(false)

  const handleDownload = async (e: React.MouseEvent) => {
    e.stopPropagation()
    try {
      const response = await fetch(asset.thumbnail)
      const blob = await response.blob()
      const downloadUrl = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = downloadUrl
      const sanitizeFilename = (name: string) => {
        return name.toLowerCase().replace(/[^a-z0-9]/g, '_').substring(0, 50)
      }
      a.download = `${sanitizeFilename(asset.name)}_${asset.id}.png`
      a.click()
      URL.revokeObjectURL(downloadUrl)
    } catch {
      console.error('Failed to download asset')
    }
  }

  const sizes = {
    sm: {
      card: 'w-32',
      image: 'aspect-square',
      title: 'text-xs',
    },
    md: {
      card: 'w-full',
      image: 'aspect-video',
      title: 'text-sm',
    },
    lg: {
      card: 'w-full',
      image: 'aspect-[4/3]',
      title: 'text-base',
    },
  }

  const handleClick = () => {
    onViewDetails?.()
  }

  const handleSelect = (e: React.MouseEvent) => {
    e.stopPropagation()
    onSelect?.(!selected)
  }

  return (
    <div
      className={cn(
        'relative rounded-xl border bg-white dark:bg-surface-900 overflow-hidden transition-all duration-200',
        'border-surface-200 dark:border-surface-700',
        selected && 'ring-2 ring-primary-500 border-primary-500',
        'hover:shadow-lg hover:border-surface-300 dark:hover:border-surface-600',
        'group cursor-pointer',
        sizes[size].card,
        className
      )}
      onClick={handleClick}
      onMouseEnter={() => setIsHovered(true)}
      onMouseLeave={() => setIsHovered(false)}
    >
      {selectable && onSelect && (
        <button
          onClick={handleSelect}
          className={cn(
            'absolute top-2 left-2 z-10 w-5 h-5 rounded border-2 transition-all',
            selected
              ? 'bg-primary-500 border-primary-500'
              : 'bg-white/80 dark:bg-surface-800/80 border-surface-300 dark:border-surface-600',
            'hover:border-primary-400'
          )}
        >
          {selected && <Check className="h-3 w-3 text-white mx-auto" />}
        </button>
      )}

      {asset.status === 'generating' && (
        <div className="absolute inset-0 z-10 bg-black/40 dark:bg-black/60 flex items-center justify-center">
          <Spinner size="lg" variant="white" />
        </div>
      )}

      <div className={cn('relative overflow-hidden', sizes[size].image)}>
        <img
          src={asset.thumbnail}
          alt={asset.name}
          className="w-full h-full object-cover transition-transform duration-300 group-hover:scale-105"
        />
        
        {isHovered && showActions && asset.status !== 'generating' && (
          <div className="absolute inset-0 bg-black/40 dark:bg-black/60 flex items-center justify-center gap-2 opacity-0 group-hover:opacity-100 transition-opacity">
            <Button
              variant="primary"
              size="sm"
              onClick={(e) => {
                e.stopPropagation()
                onViewDetails?.()
              }}
              leftIcon={<Eye className="h-4 w-4" />}
              className="bg-white dark:bg-surface-800 text-surface-900 dark:text-surface-100 hover:bg-surface-100 dark:hover:bg-surface-700"
            >
              View
            </Button>
            <Button
              variant="primary"
              size="sm"
              onClick={handleDownload}
              leftIcon={<Download className="h-4 w-4" />}
              className="bg-white dark:bg-surface-800 text-surface-900 dark:text-surface-100 hover:bg-surface-100 dark:hover:bg-surface-700"
            >
              Download
            </Button>
          </div>
        )}

        <div className="absolute top-2 right-2 flex flex-col gap-1">
          <AssetStatusBadge status={asset.status} size="sm" />
          {asset.qcScore !== undefined && (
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
          )}
        </div>
      </div>

      <div className="p-2.5">
        <div className="flex items-start justify-between">
          <div className="min-w-0 flex-1">
            <p className={cn('font-medium text-surface-900 dark:text-surface-100 truncate', sizes[size].title)}>
              {asset.name}
            </p>
            <Badge variant="default" size="sm" className="mt-1 capitalize">
              {asset.type}
            </Badge>
          </div>
        </div>

        {showActions && asset.status !== 'generating' && size === 'md' && (
          <div className="flex gap-1 mt-2">
            {asset.status !== 'approved' && (
              <Button
                variant="ghost"
                size="sm"
                onClick={(e) => {
                  e.stopPropagation()
                  onApprove?.()
                }}
                leftIcon={<Check className="h-3 w-3" />}
                className="flex-1 text-xs text-success-600 dark:text-success-400 hover:text-success-700 dark:hover:text-success-300 hover:bg-success-50 dark:hover:bg-success-900/20"
              >
                Approve
              </Button>
            )}
            {asset.status !== 'approved' && (
              <Button
                variant="ghost"
                size="sm"
                onClick={(e) => {
                  e.stopPropagation()
                  onRegenerate?.()
                }}
                leftIcon={<RefreshCcw className="h-3 w-3" />}
                className="flex-1 text-xs"
              >
                Regen
              </Button>
            )}
          </div>
        )}
      </div>
    </div>
  )
}

interface AssetCardSkeletonProps {
  size?: 'sm' | 'md' | 'lg'
  className?: string
}

const AssetCardSkeleton: React.FC<AssetCardSkeletonProps> = ({ size = 'md', className }) => {
  const sizes = {
    sm: { card: 'w-32', image: 'aspect-square' },
    md: { card: 'w-full', image: 'aspect-video' },
    lg: { card: 'w-full', image: 'aspect-[4/3]' },
  }

  return (
    <div
      className={cn(
        'rounded-xl border border-surface-200 dark:border-surface-700 overflow-hidden animate-pulse',
        sizes[size].card,
        className
      )}
    >
      <div className={cn('bg-surface-200 dark:bg-surface-700', sizes[size].image)} />
      <div className="p-2.5 space-y-2">
        <div className="h-4 bg-surface-200 dark:bg-surface-700 rounded w-3/4" />
        <div className="h-3 bg-surface-200 dark:bg-surface-700 rounded w-1/2" />
      </div>
    </div>
  )
}

export { AssetCard, AssetCardSkeleton }
export type { AssetCardProps }