import React from 'react'
import { cn } from '../../lib/utils'
import { Shot } from './types'
import { ShotThumbnail } from './ShotThumbnail'

interface ShotGridProps {
  shots: Shot[]
  onShotClick?: (shot: Shot) => void
  className?: string
}

const ShotGrid: React.FC<ShotGridProps> = ({ shots, onShotClick, className }) => {
  return (
    <div
      className={cn(
        'grid gap-2',
        'grid-cols-8 lg:grid-cols-10',
        className
      )}
    >
      {shots.map((shot) => (
        <ShotThumbnail
          key={shot.id}
          shot={shot}
          onClick={() => onShotClick?.(shot)}
        />
      ))}
    </div>
  )
}

export { ShotGrid }
