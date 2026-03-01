import { ProgressBar } from '../ui/ProgressBar'
import { formatBytes } from '../../lib/utils'

interface StorageInfoProps {
  usedBytes: number
  totalBytes: number
  monthlyCost: number
}

export function StorageInfo({ usedBytes, totalBytes, monthlyCost }: StorageInfoProps) {
  const percentage = (usedBytes / totalBytes) * 100

  return (
    <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 py-4 px-6 bg-surface-50 dark:bg-surface-800/50 rounded-xl">
      <div className="flex-1 w-full sm:w-auto">
        <div className="flex items-center justify-between mb-2">
          <span className="text-sm font-medium text-surface-700 dark:text-surface-300">
            Storage
          </span>
          <span className="text-sm text-surface-500 dark:text-surface-400">
            {formatBytes(usedBytes)} / {formatBytes(totalBytes)}
          </span>
        </div>
        <ProgressBar
          value={percentage}
          variant={percentage > 90 ? 'error' : percentage > 70 ? 'warning' : 'primary'}
          size="sm"
        />
      </div>
      
      <div className="flex items-center gap-2 text-sm">
        <span className="text-surface-500 dark:text-surface-400">This month:</span>
        <span className="font-semibold text-surface-900 dark:text-surface-100">
          ${monthlyCost.toFixed(2)}
        </span>
      </div>
    </div>
  )
}