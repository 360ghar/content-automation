import React, { useState, useMemo } from 'react'
import { cn } from '../../lib/utils'
import { Badge } from '../ui/Badge'
import { Button } from '../ui/Button'
import { Input } from '../ui/Input'
import { AssetCard, AssetCardSkeleton, type Asset } from './AssetCard'
import { BatchActions } from './BatchActions'
import {
  Filter,
  Search,
  Grid,
  List,
  Image,
  MapPin,
  Package,
  Check,
} from 'lucide-react'

type ViewMode = 'grid' | 'list'
type FilterType = 'all' | 'character' | 'location' | 'prop' | 'style_frame' | 'start_frame'
type FilterStatus = 'all' | 'pending' | 'approved' | 'generating' | 'failed'

interface AssetGalleryProps {
  assets: Asset[]
  onApprove?: (assetId: string) => void
  onApproveSelected?: (assetIds: string[]) => void
  onRegenerate?: (assetId: string, feedback?: string) => void
  onRegenerateSelected?: (assetIds: string[]) => void
  onViewDetails?: (asset: Asset) => void
  loading?: boolean
  selectable?: boolean
  className?: string
}

const AssetGallery: React.FC<AssetGalleryProps> = ({
  assets,
  onApprove,
  onApproveSelected,
  onRegenerate,
  onRegenerateSelected,
  onViewDetails,
  loading = false,
  selectable = true,
  className,
}) => {
  const [viewMode, setViewMode] = useState<ViewMode>('grid')
  const [filterType, setFilterType] = useState<FilterType>('all')
  const [filterStatus, setFilterStatus] = useState<FilterStatus>('all')
  const [searchQuery, setSearchQuery] = useState('')
  const [selectedIds, setSelectedIds] = useState<Set<string>>(new Set())

  const filteredAssets = useMemo(() => {
    return assets.filter((asset) => {
      const matchesType = filterType === 'all' || asset.type === filterType
      const matchesStatus = filterStatus === 'all' || asset.status === filterStatus
      const matchesSearch =
        searchQuery === '' ||
        asset.name.toLowerCase().includes(searchQuery.toLowerCase())
      return matchesType && matchesStatus && matchesSearch
    })
  }, [assets, filterType, filterStatus, searchQuery])

  const groupedAssets = useMemo(() => {
    const groups: Record<string, Asset[]> = {
      character: [],
      location: [],
      prop: [],
      style_frame: [],
      start_frame: [],
    }
    filteredAssets.forEach((asset) => {
      if (groups[asset.type]) {
        groups[asset.type].push(asset)
      }
    })
    return groups
  }, [filteredAssets])

  const stats = useMemo(() => {
    const pending = assets.filter((a) => a.status === 'pending').length
    const approved = assets.filter((a) => a.status === 'approved').length
    const generating = assets.filter((a) => a.status === 'generating').length
    const failed = assets.filter((a) => a.status === 'failed').length
    return { pending, approved, generating, failed, total: assets.length }
  }, [assets])

  const toggleSelect = (assetId: string) => {
    setSelectedIds((prev) => {
      const next = new Set(prev)
      if (next.has(assetId)) {
        next.delete(assetId)
      } else {
        next.add(assetId)
      }
      return next
    })
  }

  const deselectAll = () => {
    setSelectedIds(new Set())
  }

  const handleApproveSelected = () => {
    if (onApproveSelected) {
      onApproveSelected(Array.from(selectedIds))
    } else if (onApprove) {
      selectedIds.forEach((id) => onApprove(id))
    }
    setSelectedIds(new Set())
  }

  const handleRegenerateSelected = () => {
    if (onRegenerateSelected) {
      onRegenerateSelected(Array.from(selectedIds))
    } else if (onRegenerate) {
      selectedIds.forEach((id) => onRegenerate(id))
    }
    setSelectedIds(new Set())
  }

  const typeFilters = [
    { value: 'all' as FilterType, label: 'All', icon: Grid, count: assets.length },
    { value: 'character' as FilterType, label: 'Characters', icon: Image, count: groupedAssets.character.length },
    { value: 'location' as FilterType, label: 'Locations', icon: MapPin, count: groupedAssets.location.length },
    { value: 'prop' as FilterType, label: 'Props', icon: Package, count: groupedAssets.prop.length },
    { value: 'style_frame' as FilterType, label: 'Style Frames', icon: Image, count: groupedAssets.style_frame.length },
    { value: 'start_frame' as FilterType, label: 'Start Frames', icon: Image, count: groupedAssets.start_frame.length },
  ]

  const statusFilters = [
    { value: 'all' as FilterStatus, label: 'All', count: stats.total },
    { value: 'pending' as FilterStatus, label: 'Pending', count: stats.pending },
    { value: 'approved' as FilterStatus, label: 'Approved', count: stats.approved },
    { value: 'generating' as FilterStatus, label: 'Generating', count: stats.generating },
    { value: 'failed' as FilterStatus, label: 'Failed', count: stats.failed },
  ]

  return (
    <div className={cn('space-y-4', className)}>
      <div className="flex flex-col sm:flex-row gap-4">
        <div className="flex-1">
          <Input
            placeholder="Search assets..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            leftIcon={<Search className="h-4 w-4" />}
            inputSize="sm"
          />
        </div>
        <div className="flex items-center gap-2">
          <div className="flex items-center border border-surface-200 dark:border-surface-700 rounded-lg overflow-hidden">
            <button
              onClick={() => setViewMode('grid')}
              className={cn(
                'p-2 transition-colors',
                viewMode === 'grid'
                  ? 'bg-primary-100 text-primary-700 dark:bg-primary-900/30 dark:text-primary-400'
                  : 'text-surface-500 hover:bg-surface-100 dark:hover:bg-surface-800'
              )}
            >
              <Grid className="h-4 w-4" />
            </button>
            <button
              onClick={() => setViewMode('list')}
              className={cn(
                'p-2 transition-colors',
                viewMode === 'list'
                  ? 'bg-primary-100 text-primary-700 dark:bg-primary-900/30 dark:text-primary-400'
                  : 'text-surface-500 hover:bg-surface-100 dark:hover:bg-surface-800'
              )}
            >
              <List className="h-4 w-4" />
            </button>
          </div>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <div className="flex items-center gap-1 mr-2">
          <Filter className="h-4 w-4 text-surface-400 dark:text-surface-500" />
          <span className="text-sm text-surface-500 dark:text-surface-400">Type:</span>
        </div>
        {typeFilters.map((filter) => (
          <button
            key={filter.value}
            onClick={() => setFilterType(filter.value)}
            className={cn(
              'flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-sm font-medium transition-colors',
              filterType === filter.value
                ? 'bg-primary-100 text-primary-700 dark:bg-primary-900/30 dark:text-primary-400'
                : 'text-surface-600 hover:bg-surface-100 dark:text-surface-400 dark:hover:bg-surface-800'
            )}
          >
            <filter.icon className="h-3.5 w-3.5" />
            {filter.label}
            <Badge variant="default" size="sm">
              {filter.count}
            </Badge>
          </button>
        ))}
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <div className="flex items-center gap-1 mr-2">
          <span className="text-sm text-surface-500 dark:text-surface-400">Status:</span>
        </div>
        {statusFilters.map((filter) => (
          <button
            key={filter.value}
            onClick={() => setFilterStatus(filter.value)}
            className={cn(
              'px-3 py-1.5 rounded-lg text-sm font-medium transition-colors',
              filterStatus === filter.value
                ? 'bg-primary-100 text-primary-700 dark:bg-primary-900/30 dark:text-primary-400'
                : 'text-surface-600 hover:bg-surface-100 dark:text-surface-400 dark:hover:bg-surface-800'
            )}
          >
            {filter.label}
            <span className="ml-1.5 text-surface-400 dark:text-surface-500">({filter.count})</span>
          </button>
        ))}
      </div>

      {selectable && selectedIds.size > 0 && (
        <BatchActions
          selectedCount={selectedIds.size}
          onApproveSelected={handleApproveSelected}
          onRegenerateSelected={handleRegenerateSelected}
          onDeselectAll={deselectAll}
        />
      )}

      {loading ? (
        <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 xl:grid-cols-6 gap-4">
          {Array.from({ length: 12 }).map((_, i) => (
            <AssetCardSkeleton key={i} />
          ))}
        </div>
      ) : viewMode === 'grid' ? (
        <div className="space-y-8">
          {typeFilters.slice(1).map((typeFilter) => {
            const typeAssets = groupedAssets[typeFilter.value]
            if (filterType !== 'all' && filterType !== typeFilter.value) return null
            if (typeAssets.length === 0) return null

            return (
              <div key={typeFilter.value}>
                <div className="flex items-center justify-between mb-4">
                  <div className="flex items-center gap-2">
                    <typeFilter.icon className="h-5 w-5 text-surface-500" />
                    <h3 className="text-lg font-semibold text-surface-900 dark:text-surface-100">
                      {typeFilter.label}
                    </h3>
                    <Badge variant="default">{typeAssets.length}</Badge>
                    <div className="flex items-center gap-1 ml-2">
                      {typeAssets.filter((a) => a.status === 'approved').length > 0 && (
                        <Badge variant="success" size="sm">
                          {typeAssets.filter((a) => a.status === 'approved').length} Approved
                        </Badge>
                      )}
                    </div>
                  </div>
                  {selectable && (
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => {
                        const pendingIds = typeAssets
                          .filter((a) => a.status === 'pending')
                          .map((a) => a.id)
                        setSelectedIds(new Set(pendingIds))
                      }}
                      leftIcon={<Check className="h-4 w-4" />}
                    >
                      Select Pending
                    </Button>
                  )}
                </div>
                <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 xl:grid-cols-6 gap-4">
                  {typeAssets.map((asset) => (
                    <AssetCard
                      key={asset.id}
                      asset={asset}
                      onApprove={() => onApprove?.(asset.id)}
                      onRegenerate={(feedback) => onRegenerate?.(asset.id, feedback)}
                      onViewDetails={() => onViewDetails?.(asset)}
                      selected={selectedIds.has(asset.id)}
                      onSelect={() => toggleSelect(asset.id)}
                      selectable={selectable}
                    />
                  ))}
                </div>
              </div>
            )
          })}
        </div>
      ) : (
        <div className="space-y-2">
          {filteredAssets.map((asset) => (
            <div
              key={asset.id}
              className={cn(
                'flex items-center gap-4 p-3 rounded-xl border transition-all cursor-pointer',
                'border-surface-200 dark:border-surface-700',
                'hover:bg-surface-50 dark:hover:bg-surface-800',
                selectedIds.has(asset.id) && 'ring-2 ring-primary-500'
              )}
              onClick={() => onViewDetails?.(asset)}
            >
              {selectable && (
                <button
                  onClick={(e) => {
                    e.stopPropagation()
                    toggleSelect(asset.id)
                  }}
                  className={cn(
                    'w-5 h-5 rounded border-2 flex-shrink-0 transition-all',
                    selectedIds.has(asset.id)
                      ? 'bg-primary-500 border-primary-500'
                      : 'border-surface-300 dark:border-surface-600'
                  )}
                >
                  {selectedIds.has(asset.id) && (
                    <Check className="h-3 w-3 text-white mx-auto" />
                  )}
                </button>
              )}
              <div className="w-16 h-12 rounded-lg overflow-hidden flex-shrink-0">
                <img
                  src={asset.thumbnail}
                  alt={asset.name}
                  className="w-full h-full object-cover"
                />
              </div>
              <div className="flex-1 min-w-0">
                <p className="font-medium text-surface-900 dark:text-surface-100 truncate">
                  {asset.name}
                </p>
                <div className="flex items-center gap-2 mt-1">
                  <Badge variant="default" size="sm" className="capitalize">
                    {asset.type}
                  </Badge>
                </div>
              </div>
              <div className="flex items-center gap-2">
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
          ))}
        </div>
      )}

      {!loading && filteredAssets.length === 0 && (
        <div className="text-center py-12">
          <div className="inline-flex items-center justify-center w-16 h-16 rounded-full bg-surface-100 dark:bg-surface-800 mb-4">
            <Image className="h-8 w-8 text-surface-400" />
          </div>
          <h3 className="text-lg font-medium text-surface-900 dark:text-surface-100 mb-2">
            No assets found
          </h3>
          <p className="text-surface-500">
            {searchQuery
              ? 'Try adjusting your search or filters'
              : 'Assets will appear here once generated'}
          </p>
        </div>
      )}
    </div>
  )
}

export { AssetGallery }
export type { AssetGalleryProps }