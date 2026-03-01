import React, { useState, useMemo } from 'react'
import * as DialogPrimitive from '@radix-ui/react-dialog'
import { cn } from '../../lib/utils'
import { Button } from '../ui/Button'
import { Badge } from '../ui/Badge'
import { ProgressBar } from '../ui/ProgressBar'
import { AssetCard } from '../assets/AssetCard'
import { AssetDetailModal } from './AssetDetailModal'
import {
  X,
  Image,
  MapPin,
  Package,
  Check,
  ArrowRight,
  Filter,
} from 'lucide-react'
import type { Asset } from '../assets/AssetCard'

interface AssetGalleryModalProps {
  open: boolean
  onClose: () => void
  assets: Asset[]
  onApprove: (assetId: string) => void
  onApproveAll: (type?: AssetType) => void
  onRegenerate: (assetId: string, feedback?: string) => void
  onContinue: () => void
}

type AssetType = 'character' | 'location' | 'prop'

interface AssetSection {
  type: AssetType
  label: string
  icon: React.ComponentType<{ className?: string }>
  assets: Asset[]
}

const AssetGalleryModal: React.FC<AssetGalleryModalProps> = ({
  open,
  onClose,
  assets,
  onApprove,
  onApproveAll,
  onRegenerate,
  onContinue,
}) => {
  const [selectedAsset, setSelectedAsset] = useState<Asset | null>(null)
  const [activeFilter, setActiveFilter] = useState<AssetType | 'all'>('all')

  const sections: AssetSection[] = useMemo(() => {
    const typeConfig: Record<AssetType, { label: string; icon: React.ComponentType<{ className?: string }> }> = {
      character: { label: 'Characters', icon: Image },
      location: { label: 'Locations', icon: MapPin },
      prop: { label: 'Props', icon: Package },
    }

    return (Object.keys(typeConfig) as AssetType[]).map((type) => ({
      type,
      ...typeConfig[type],
      assets: assets.filter((a) => a.type === type),
    }))
  }, [assets])

  const progress = useMemo(() => {
    const total = assets.length
    const approved = assets.filter((a) => a.status === 'approved').length
    return { approved, total }
  }, [assets])

  const allApproved = progress.approved === progress.total && progress.total > 0

  const getStatusCounts = (sectionAssets: Asset[]) => {
    const counts = {
      pending: 0,
      approved: 0,
      generating: 0,
      failed: 0,
    }
    sectionAssets.forEach((a) => {
      counts[a.status]++
    })
    return counts
  }

  return (
    <>
      <DialogPrimitive.Root open={open} onOpenChange={(isOpen) => !isOpen && onClose()}>
        <DialogPrimitive.Portal>
          <DialogPrimitive.Overlay
            className={cn(
              'fixed inset-0 z-50 bg-black/60 backdrop-blur-sm',
              'data-[state=open]:animate-fade-in data-[state=closed]:animate-fade-out'
            )}
          />
          <DialogPrimitive.Content
            className={cn(
              'fixed inset-0 z-50 overflow-hidden',
              'bg-surface-50 dark:bg-surface-950',
              'flex flex-col',
              'data-[state=open]:animate-fade-in data-[state=closed]:animate-fade-out'
            )}
          >
            <div className="flex items-center justify-between px-6 py-4 bg-white dark:bg-surface-900 border-b border-surface-200 dark:border-surface-800">
              <div className="flex items-center gap-4">
                <div className="p-2 rounded-xl bg-primary-100 dark:bg-primary-900/30">
                  <Image className="h-5 w-5 text-primary-600 dark:text-primary-400" />
                </div>
                <div>
                  <DialogPrimitive.Title className="text-xl font-semibold text-surface-900 dark:text-surface-100">
                    Asset Gallery
                  </DialogPrimitive.Title>
                  <DialogPrimitive.Description className="text-sm text-surface-500 dark:text-surface-400">
                    Review and approve assets before generation
                  </DialogPrimitive.Description>
                </div>
              </div>
              <div className="flex items-center gap-4">
                <div className="flex items-center gap-3 px-4 py-2 rounded-xl bg-surface-100 dark:bg-surface-800">
                  <span className="text-sm text-surface-600 dark:text-surface-400">
                    {progress.approved} of {progress.total} approved
                  </span>
                  <ProgressBar
                    value={progress.approved}
                    max={progress.total}
                    variant={allApproved ? 'success' : 'primary'}
                    className="w-24"
                  />
                </div>
                <DialogPrimitive.Close asChild>
                  <button
                    className={cn(
                      'rounded-lg p-2 text-surface-400 hover:text-surface-600',
                      'hover:bg-surface-100 dark:hover:bg-surface-800',
                      'transition-colors duration-200'
                    )}
                    aria-label="Close"
                  >
                    <X className="h-5 w-5" />
                  </button>
                </DialogPrimitive.Close>
              </div>
            </div>

            <div className="border-b border-surface-200 dark:border-surface-800 bg-white dark:bg-surface-900 px-6 py-3">
              <div className="flex items-center gap-2">
                <Filter className="h-4 w-4 text-surface-400" />
                <button
                  onClick={() => setActiveFilter('all')}
                  className={cn(
                    'px-3 py-1.5 rounded-lg text-sm font-medium transition-colors',
                    activeFilter === 'all'
                      ? 'bg-primary-100 text-primary-700 dark:bg-primary-900/30 dark:text-primary-400'
                      : 'text-surface-600 hover:bg-surface-100 dark:text-surface-400 dark:hover:bg-surface-800'
                  )}
                >
                  All ({assets.length})
                </button>
                {sections.map((section) => (
                  <button
                    key={section.type}
                    onClick={() => setActiveFilter(section.type)}
                    className={cn(
                      'px-3 py-1.5 rounded-lg text-sm font-medium transition-colors',
                      activeFilter === section.type
                        ? 'bg-primary-100 text-primary-700 dark:bg-primary-900/30 dark:text-primary-400'
                        : 'text-surface-600 hover:bg-surface-100 dark:text-surface-400 dark:hover:bg-surface-800'
                    )}
                  >
                    {section.label} ({section.assets.length})
                  </button>
                ))}
              </div>
            </div>

            <div className="flex-1 overflow-y-auto px-6 py-6">
              <div className="max-w-7xl mx-auto space-y-8">
                {sections
                  .filter((s) => activeFilter === 'all' || s.type === activeFilter)
                  .map((section) => {
                    const statusCounts = getStatusCounts(section.assets)
                    const sectionApproved = section.assets.length > 0 && 
                      statusCounts.approved === section.assets.length

                    return (
                      <div key={section.type}>
                        <div className="flex items-center justify-between mb-4">
                          <div className="flex items-center gap-3">
                            <section.icon className="h-5 w-5 text-surface-500" />
                            <h3 className="text-lg font-semibold text-surface-900 dark:text-surface-100">
                              {section.label}
                            </h3>
                            <Badge variant="default" size="sm">
                              {section.assets.length}
                            </Badge>
                            <div className="flex items-center gap-2 ml-2">
                              {statusCounts.approved > 0 && (
                                <Badge variant="success" size="sm">
                                  {statusCounts.approved} Approved
                                </Badge>
                              )}
                              {statusCounts.pending > 0 && (
                                <Badge variant="warning" size="sm">
                                  {statusCounts.pending} Pending
                                </Badge>
                              )}
                              {statusCounts.generating > 0 && (
                                <Badge variant="info" size="sm" dot>
                                  {statusCounts.generating} Generating
                                </Badge>
                              )}
                              {statusCounts.failed > 0 && (
                                <Badge variant="error" size="sm">
                                  {statusCounts.failed} Failed
                                </Badge>
                              )}
                            </div>
                          </div>
                          {!sectionApproved && section.assets.length > 0 && (
                            <Button
                              variant="outline"
                              size="sm"
                              onClick={() => onApproveAll(section.type)}
                              leftIcon={<Check className="h-4 w-4" />}
                              disabled={statusCounts.pending === 0}
                            >
                              Approve All
                            </Button>
                          )}
                        </div>

                        <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 xl:grid-cols-6 gap-4">
                          {section.assets.map((asset) => (
                            <AssetCard
                              key={asset.id}
                              asset={asset}
                              onApprove={() => onApprove(asset.id)}
                              onRegenerate={(feedback) => onRegenerate(asset.id, feedback)}
                              onViewDetails={() => setSelectedAsset(asset)}
                            />
                          ))}
                        </div>

                        {section.assets.length === 0 && (
                          <div className="text-center py-12 bg-surface-100 dark:bg-surface-800 rounded-xl">
                            <p className="text-surface-500">No {section.label.toLowerCase()} assets yet</p>
                          </div>
                        )}
                      </div>
                    )
                  })}
              </div>
            </div>

            <div className="px-6 py-4 bg-white dark:bg-surface-900 border-t border-surface-200 dark:border-surface-800">
              <div className="flex items-center justify-between">
                <div className="text-sm text-surface-500 dark:text-surface-400">
                  {allApproved ? (
                    <span className="text-success-600 dark:text-success-400 font-medium">
                      All assets approved. Ready to continue.
                    </span>
                  ) : (
                    <span>
                      Approve all assets to continue to generation
                    </span>
                  )}
                </div>
                <Button
                  variant="primary"
                  size="lg"
                  onClick={onContinue}
                  disabled={!allApproved}
                  rightIcon={<ArrowRight className="h-4 w-4" />}
                >
                  Continue to Generation
                </Button>
              </div>
            </div>
          </DialogPrimitive.Content>
        </DialogPrimitive.Portal>
      </DialogPrimitive.Root>

      {selectedAsset && (
        <AssetDetailModal
          open={!!selectedAsset}
          onClose={() => setSelectedAsset(null)}
          asset={selectedAsset}
          onApprove={() => {
            onApprove(selectedAsset.id)
            setSelectedAsset(null)
          }}
          onRegenerate={(feedback) => {
            onRegenerate(selectedAsset.id, feedback)
            setSelectedAsset(null)
          }}
        />
      )}
    </>
  )
}

export { AssetGalleryModal }
export type { AssetGalleryModalProps }