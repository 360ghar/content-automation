import React from 'react'
import { Badge } from '@/components/ui/Badge'
import type { ShotDetails } from '@/components/pipeline'
import { Video } from 'lucide-react'
import { statusVariant } from '@/lib/statusVariant'

const StatusBadge: React.FC<{ status: string }> = ({ status }) => (
  <Badge variant={statusVariant(status)}>{status}</Badge>
)

/* ------------------------------------------------------------------ */
/*  ShotCard                                                          */
/* ------------------------------------------------------------------ */

export interface ShotCardProps {
  shot: ShotDetails
  isSelected: boolean
  onSelect: () => void
}

export const ShotCard: React.FC<ShotCardProps> = ({ shot, isSelected, onSelect }) => {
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
        {shot.frameAsset?.thumbnail || shot.frameAsset?.fileUrl || shot.videoAsset?.thumbnail || shot.videoAsset?.fileUrl ? (
          <img
            src={
              shot.frameAsset?.thumbnail ||
              shot.frameAsset?.fileUrl ||
              shot.videoAsset?.thumbnail ||
              shot.videoAsset?.fileUrl
            }
            alt={`Shot ${shot.number}`}
            className="h-full w-full object-cover"
          />
        ) : (
          <div className="flex h-full items-center justify-center">
            <Video className="h-8 w-8 text-surface-400 dark:text-surface-600" />
          </div>
        )}
        <div className="absolute left-2 top-2">
          <Badge variant="default">#{shot.number}</Badge>
        </div>
        <div className="absolute right-2 top-2">
          <StatusBadge status={shot.status} />
        </div>
      </div>
      <div className="space-y-1 p-3">
        <div className="truncate font-medium text-surface-800 dark:text-surface-200">{shot.shotType.replace(/_/g, ' ')}</div>
        <div className="line-clamp-2 text-sm text-surface-500 dark:text-surface-400">{shot.actionDescription || shot.emotionalBeat || 'No description available'}</div>
      </div>
    </button>
  )
}

/* ------------------------------------------------------------------ */
/*  ReviewShotGrid                                                    */
/* ------------------------------------------------------------------ */

export interface ReviewShotGridProps {
  shots: ShotDetails[]
  selectedId?: string
  onSelect: (shotId: string) => void
}

export const ReviewShotGrid: React.FC<ReviewShotGridProps> = ({ shots, selectedId, onSelect }) => {
  return (
    <div className="p-6 grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
      {shots.map((shot) => (
        <ShotCard
          key={shot.id}
          shot={shot}
          isSelected={selectedId === shot.id}
          onSelect={() => onSelect(shot.id)}
        />
      ))}
    </div>
  )
}
