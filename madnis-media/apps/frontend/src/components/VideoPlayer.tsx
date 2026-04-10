import React, { useRef, useState, useEffect, useCallback } from 'react'
import { Play, Pause, Volume2, VolumeX, Maximize, Minimize } from 'lucide-react'
import { cn } from '@/lib/utils'
import { Spinner } from './ui/Spinner'
import {
  getVideoProgressPercent,
  shouldCommitDisplayedTimeUpdate,
} from './videoPlayerState'

export interface VideoPlayerProps {
  src: string
  poster?: string
  aspectRatio?: '16:9' | '9:16' | '1:1' | '4:3' | '21:9'
  autoPlay?: boolean
  loop?: boolean
  muted?: boolean
  className?: string
  onEnded?: () => void
  onError?: (error: Error) => void
}

const aspectRatioClasses: Record<string, string> = {
  '16:9': 'aspect-video',
  '9:16': 'aspect-[9/16]',
  '1:1': 'aspect-square',
  '4:3': 'aspect-[4/3]',
  '21:9': 'aspect-[21/9]',
}

const VideoPlayer: React.FC<VideoPlayerProps> = ({
  src,
  poster,
  aspectRatio = '16:9',
  autoPlay = false,
  loop = false,
  muted = false,
  className,
  onEnded,
  onError,
}) => {
  const videoRef = useRef<HTMLVideoElement>(null)
  const containerRef = useRef<HTMLDivElement>(null)
  const progressRef = useRef<HTMLDivElement>(null)
  const progressFillRef = useRef<HTMLDivElement>(null)
  const latestCallbacksRef = useRef({ onEnded, onError })
  const displayedTimeRef = useRef(0)
  const durationRef = useRef(0)
  const lastCommittedAtRef = useRef(0)

  const [isPlaying, setIsPlaying] = useState(false)
  const [isMuted, setIsMuted] = useState(muted)
  const [isFullscreen, setIsFullscreen] = useState(false)
  const [currentTime, setCurrentTime] = useState(0)
  const [duration, setDuration] = useState(0)
  const [isLoading, setIsLoading] = useState(true)
  const [showControls, setShowControls] = useState(true)
  const [isHovering, setIsHovering] = useState(false)

  const hideControlsTimeout = useRef<ReturnType<typeof setTimeout> | null>(null)

  useEffect(() => {
    latestCallbacksRef.current = { onEnded, onError }
  }, [onEnded, onError])

  const syncProgressBar = useCallback((timeSeconds: number, totalDurationSeconds: number) => {
    if (!progressFillRef.current) return
    progressFillRef.current.style.width = `${getVideoProgressPercent(timeSeconds, totalDurationSeconds)}%`
  }, [])

  useEffect(() => {
    const video = videoRef.current
    if (!video) return

    const handleLoadedMetadata = () => {
      durationRef.current = video.duration
      displayedTimeRef.current = video.currentTime
      lastCommittedAtRef.current = Date.now()
      setDuration(video.duration)
      setCurrentTime(video.currentTime)
      syncProgressBar(video.currentTime, video.duration)
      setIsLoading(false)
    }

    const handleTimeUpdate = () => {
      const nextTime = video.currentTime
      const totalDuration = durationRef.current || video.duration
      const nowMs = Date.now()

      syncProgressBar(nextTime, totalDuration)

      if (
        shouldCommitDisplayedTimeUpdate({
          lastCommittedAtMs: lastCommittedAtRef.current,
          nowMs,
          previousTimeSeconds: displayedTimeRef.current,
          nextTimeSeconds: nextTime,
          durationSeconds: totalDuration,
        })
      ) {
        displayedTimeRef.current = nextTime
        lastCommittedAtRef.current = nowMs
        setCurrentTime(nextTime)
      }
    }

    const handleEnded = () => {
      setIsPlaying(false)
      latestCallbacksRef.current.onEnded?.()
    }

    const handleError = () => {
      setIsLoading(false)
      latestCallbacksRef.current.onError?.(new Error('Video failed to load'))
    }

    const handlePlay = () => setIsPlaying(true)
    const handlePause = () => setIsPlaying(false)
    const handleWaiting = () => setIsLoading(true)
    const handleCanPlay = () => setIsLoading(false)

    video.addEventListener('loadedmetadata', handleLoadedMetadata)
    video.addEventListener('timeupdate', handleTimeUpdate)
    video.addEventListener('ended', handleEnded)
    video.addEventListener('error', handleError)
    video.addEventListener('play', handlePlay)
    video.addEventListener('pause', handlePause)
    video.addEventListener('waiting', handleWaiting)
    video.addEventListener('canplay', handleCanPlay)

    return () => {
      video.removeEventListener('loadedmetadata', handleLoadedMetadata)
      video.removeEventListener('timeupdate', handleTimeUpdate)
      video.removeEventListener('ended', handleEnded)
      video.removeEventListener('error', handleError)
      video.removeEventListener('play', handlePlay)
      video.removeEventListener('pause', handlePause)
      video.removeEventListener('waiting', handleWaiting)
      video.removeEventListener('canplay', handleCanPlay)
    }
  }, [syncProgressBar])

  useEffect(() => {
    const handleFullscreenChange = () => {
      setIsFullscreen(!!document.fullscreenElement)
    }

    document.addEventListener('fullscreenchange', handleFullscreenChange)
    return () => {
      document.removeEventListener('fullscreenchange', handleFullscreenChange)
    }
  }, [])

  useEffect(() => {
    if (isPlaying && !isHovering) {
      hideControlsTimeout.current = setTimeout(() => {
        setShowControls(false)
      }, 3000)
    } else {
      setShowControls(true)
    }

    return () => {
      if (hideControlsTimeout.current) {
        clearTimeout(hideControlsTimeout.current)
      }
    }
  }, [isPlaying, isHovering])

  const togglePlay = useCallback(() => {
    const video = videoRef.current
    if (!video) return

    if (isPlaying) {
      video.pause()
    } else {
      video.play()
    }
  }, [isPlaying])

  const toggleMute = useCallback(() => {
    const video = videoRef.current
    if (!video) return

    video.muted = !isMuted
    setIsMuted(!isMuted)
  }, [isMuted])

  const toggleFullscreen = useCallback(async () => {
    const container = containerRef.current
    if (!container) return

    if (isFullscreen) {
      await document.exitFullscreen()
    } else {
      await container.requestFullscreen()
    }
  }, [isFullscreen])

  const handleProgressClick = useCallback((e: React.MouseEvent<HTMLDivElement>) => {
    const video = videoRef.current
    const progress = progressRef.current
    if (!video || !progress) return

    const rect = progress.getBoundingClientRect()
    const pos = (e.clientX - rect.left) / rect.width
    const nextTime = pos * duration
    video.currentTime = nextTime
    displayedTimeRef.current = nextTime
    lastCommittedAtRef.current = Date.now()
    setCurrentTime(nextTime)
    syncProgressBar(nextTime, duration)
  }, [duration, syncProgressBar])

  const handleKeyDown = useCallback((e: React.KeyboardEvent) => {
    switch (e.key) {
      case ' ':
      case 'k':
        e.preventDefault()
        togglePlay()
        break
      case 'm':
        toggleMute()
        break
      case 'f':
        toggleFullscreen()
        break
      case 'ArrowLeft':
        if (videoRef.current) {
          videoRef.current.currentTime = Math.max(0, videoRef.current.currentTime - 5)
        }
        break
      case 'ArrowRight':
        if (videoRef.current) {
          videoRef.current.currentTime = Math.min(duration, videoRef.current.currentTime + 5)
        }
        break
    }
  }, [togglePlay, toggleMute, toggleFullscreen, duration])

  const formatTime = (time: number) => {
    const minutes = Math.floor(time / 60)
    const seconds = Math.floor(time % 60)
    return `${minutes}:${seconds.toString().padStart(2, '0')}`
  }

  return (
    <div
      ref={containerRef}
      className={cn(
        'relative bg-black rounded-lg overflow-hidden group',
        aspectRatioClasses[aspectRatio],
        className
      )}
      onMouseEnter={() => setIsHovering(true)}
      onMouseLeave={() => setIsHovering(false)}
      onKeyDown={handleKeyDown}
      tabIndex={0}
    >
      <video
        ref={videoRef}
        src={src}
        poster={poster}
        autoPlay={autoPlay}
        loop={loop}
        muted={muted}
        playsInline
        className="w-full h-full object-contain"
        onClick={togglePlay}
      />

      {isLoading && (
        <div className="absolute inset-0 flex items-center justify-center bg-black/30">
          <Spinner size="lg" variant="white" />
        </div>
      )}

      <div
        className={cn(
          'absolute inset-0 transition-opacity duration-300',
          showControls ? 'opacity-100' : 'opacity-0 pointer-events-none'
        )}
      >
        <div
          className="absolute inset-0 flex items-center justify-center cursor-pointer"
          onClick={togglePlay}
        >
          {!isPlaying && !isLoading && (
            <div className="w-16 h-16 rounded-full bg-white/20 backdrop-blur-sm flex items-center justify-center">
              <Play className="w-8 h-8 text-white ml-1" />
            </div>
          )}
        </div>

        <div className="absolute bottom-0 left-0 right-0 bg-gradient-to-t from-black/80 to-transparent p-4">
          <div
            ref={progressRef}
            className="w-full h-1 bg-white/30 rounded-full cursor-pointer mb-3"
            onClick={handleProgressClick}
          >
            <div
              ref={progressFillRef}
              className="h-full bg-primary-500 rounded-full relative"
              style={{ width: '0%' }}
            >
              <div className="absolute right-0 top-1/2 -translate-y-1/2 w-3 h-3 bg-white rounded-full shadow-lg opacity-0 group-hover:opacity-100 transition-opacity" />
            </div>
          </div>

          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <button
                onClick={togglePlay}
                className="w-8 h-8 flex items-center justify-center text-white hover:bg-white/20 rounded-lg transition-colors"
              >
                {isPlaying ? (
                  <Pause className="w-5 h-5" />
                ) : (
                  <Play className="w-5 h-5 ml-0.5" />
                )}
              </button>

              <button
                onClick={toggleMute}
                className="w-8 h-8 flex items-center justify-center text-white hover:bg-white/20 rounded-lg transition-colors"
              >
                {isMuted ? (
                  <VolumeX className="w-5 h-5" />
                ) : (
                  <Volume2 className="w-5 h-5" />
                )}
              </button>

              <span className="text-sm text-white/80">
                {formatTime(currentTime)} / {formatTime(duration)}
              </span>
            </div>

            <button
              onClick={toggleFullscreen}
              className="w-8 h-8 flex items-center justify-center text-white hover:bg-white/20 rounded-lg transition-colors"
            >
              {isFullscreen ? (
                <Minimize className="w-5 h-5" />
              ) : (
                <Maximize className="w-5 h-5" />
              )}
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}

export { VideoPlayer }
