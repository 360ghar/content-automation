import React from 'react'
import { cn } from '../../lib/utils'
import { AudioTrack } from './types'
import { Card } from '../ui/Card'
import { Badge } from '../ui/Badge'
import { Button } from '../ui/Button'

interface AudioTabProps {
  tracks: AudioTrack[]
  onPreview?: (track: AudioTrack) => void
  onRegenerate?: (track: AudioTrack) => void
  onEdit?: (track: AudioTrack) => void
  className?: string
}

const AudioTab: React.FC<AudioTabProps> = ({
  tracks,
  onPreview,
  onRegenerate,
  onEdit,
  className,
}) => {
  const dialogueTracks = tracks.filter((t) => t.type === 'dialogue')
  const musicTracks = tracks.filter((t) => t.type === 'music')
  const sfxTracks = tracks.filter((t) => t.type === 'sfx')

  const renderWaveform = () => (
    <div className="h-12 bg-surface-100 dark:bg-surface-800 rounded-lg flex items-center justify-center gap-0.5 px-2">
      {Array.from({ length: 60 }).map((_, i) => {
        const height = ((i * 7 + 13) % 70) + 30  // deterministic pseudo-random
        return (
          <div
            key={i}
            className="w-1 bg-primary-300 dark:bg-primary-600 rounded-full"
            style={{
              height: `${height}%`,
            }}
          />
        )
      })}
    </div>
  )

  const renderTrackSection = (title: string, sectionTracks: AudioTrack[]) => (
    <div className="mb-6">
      <h3 className="text-sm font-semibold text-surface-700 dark:text-surface-300 mb-3">{title}</h3>
      <div className="space-y-2">
        {sectionTracks.map((track) => (
          <Card key={track.id} className="p-3">
            <div className="flex items-start justify-between mb-2">
              <div>
                <p className="text-sm font-medium text-surface-700 dark:text-surface-300">{track.name}</p>
                <div className="flex items-center gap-2 mt-1">
                  {track.character && (
                    <span className="text-xs text-surface-500 dark:text-surface-400">Character: {track.character}</span>
                  )}
                  {track.mood && (
                    <Badge variant="default" size="sm">
                      {track.mood}
                    </Badge>
                  )}
                  {track.tempo && (
                    <span className="text-xs text-surface-500 dark:text-surface-400">{track.tempo} BPM</span>
                  )}
                  {track.duration && (
                    <span className="text-xs text-surface-500 dark:text-surface-400">{track.duration}s</span>
                  )}
                </div>
              </div>
              <Badge
                variant={
                  track.status === 'complete' ? 'success' :
                  track.status === 'generating' ? 'info' :
                  track.status === 'failed' ? 'error' : 'default'
                }
              >
                {track.status}
              </Badge>
            </div>

            {renderWaveform()}

            <div className="flex items-center gap-2 mt-3">
              <Button
                variant="outline"
                size="sm"
                onClick={() => onPreview?.(track)}
                leftIcon={
                  <svg className="w-4 h-4" fill="currentColor" viewBox="0 0 20 20">
                    <path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zM9.555 7.168A1 1 0 008 8v4a1 1 0 001.555.832l3-2a1 1 0 000-1.664l-3-2z" clipRule="evenodd" />
                  </svg>
                }
              >
                Preview
              </Button>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => onEdit?.(track)}
              >
                Edit
              </Button>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => onRegenerate?.(track)}
              >
                Regenerate
              </Button>
            </div>
          </Card>
        ))}
        {sectionTracks.length === 0 && (
          <p className="text-sm text-surface-400 dark:text-surface-500 py-4 text-center">No tracks yet</p>
        )}
      </div>
    </div>
  )

  return (
    <div className={cn('', className)}>
      {renderTrackSection('Dialogue Tracks', dialogueTracks)}
      {renderTrackSection('Music', musicTracks)}
      {renderTrackSection('Sound Effects', sfxTracks)}
    </div>
  )
}

export { AudioTab }
