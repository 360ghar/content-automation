import { cn } from '@/lib/utils'

const ASPECT_RATIOS: Record<string, string> = {
  '16:9': 'aspect-video',
  '9:16': 'aspect-[9/16]',
  '1:1': 'aspect-square',
  '4:3': 'aspect-[4/3]',
}

interface ImageSkeletonProps {
  aspectRatio?: string
  label?: string
  className?: string
}

export function ImageSkeleton({
  aspectRatio = '16:9',
  label = 'Generating image...',
  className,
}: ImageSkeletonProps) {
  const aspectClass = ASPECT_RATIOS[aspectRatio] || ASPECT_RATIOS['16:9']

  return (
    <div
      className={cn(
        'relative w-full max-w-md overflow-hidden rounded-xl border border-surface-200 dark:border-surface-700',
        aspectClass,
        className
      )}
    >
      {/* Shimmer background */}
      <div
        className={cn(
          'absolute inset-0',
          'bg-gradient-to-r from-surface-200 via-surface-100 to-surface-200',
          'dark:from-surface-700 dark:via-surface-600 dark:to-surface-700',
          'bg-[length:200%_100%] animate-shimmer'
        )}
      />

      {/* Status indicator */}
      <div className="absolute inset-0 flex flex-col items-center justify-center gap-2">
        <div className="flex items-center gap-2 bg-white/80 dark:bg-surface-900/80 backdrop-blur-sm rounded-full px-3 py-1.5 shadow-soft">
          <span className="relative flex h-2.5 w-2.5">
            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-primary-400 opacity-75" />
            <span className="relative inline-flex rounded-full h-2.5 w-2.5 bg-primary-500" />
          </span>
          <span className="text-xs font-medium text-surface-600 dark:text-surface-300">
            {label}
          </span>
        </div>
      </div>
    </div>
  )
}
