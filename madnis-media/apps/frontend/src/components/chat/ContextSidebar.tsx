import React from 'react'
import { cn } from '../../lib/utils'
import { Card, CardHeader, CardBody } from '../ui/Card'
import { Button } from '../ui/Button'
import { Badge } from '../ui/Badge'
import { ProgressBar } from '../ui/ProgressBar'
import { VideoPreview } from './MessageTypes/VideoPreview'
import { CheckpointInline } from '../checkpoints/CheckpointIndicator'
import {
  LiveActivityFeed,
  ShotProgressGrid,
  CurrentOperationCard,
} from '../sidebar'
import {
  Sparkles,
  FileText,
  Image,
  Play,
  Download,
  Share2,
  Clock,
  CheckCircle,
} from 'lucide-react'
import type {
  PipelinePhase,
  Asset,
  IdeaDocument,
  ShotProgress,
  CurrentOperation,
  ActivityEntry,
} from '../../types'
import { PipelinePhase as PP } from '@madnis-media/shared'

interface ContextSidebarProps {
  phase: PipelinePhase | null
  ideaDocument?: IdeaDocument | null
  assets?: Asset[]
  progress?: number
  estimatedTime?: number
  videoUrl?: string
  onExport?: () => void
  onShare?: () => void
  checkpointRequired?: boolean
  checkpointName?: string
  onOpenCheckpoint?: () => void
  // New props for enhanced progress
  shotProgress?: Record<string, ShotProgress>
  currentOperation?: CurrentOperation | null
  activityLog?: ActivityEntry[]
  totalShots?: number
  className?: string
}

const PHASE_INFO: Record<PipelinePhase, { label: string; description: string; icon: React.ReactNode }> = {
  [PP.IDEATION]: {
    label: 'Ideation',
    description: 'Defining your video concept',
    icon: <Sparkles className="h-5 w-5" />,
  },
  [PP.SCRIPT_GENERATION]: {
    label: 'Script Writing',
    description: 'Creating the narrative',
    icon: <FileText className="h-5 w-5" />,
  },
  [PP.ASSET_GENERATION]: {
    label: 'Asset Generation',
    description: 'Creating visual elements',
    icon: <Image className="h-5 w-5" />,
  },
  [PP.SHOT_PROMPT_BUILDING]: {
    label: 'Shot Prompts',
    description: 'Preparing shot instructions',
    icon: <Play className="h-5 w-5" />,
  },
  [PP.FRAME_GENERATION]: {
    label: 'Frame Generation',
    description: 'Generating keyframes',
    icon: <Play className="h-5 w-5" />,
  },
  [PP.VIDEO_GENERATION]: {
    label: 'Video Editing',
    description: 'Assembling the video',
    icon: <Play className="h-5 w-5" />,
  },
  [PP.AUDIO_PRODUCTION]: {
    label: 'Audio Production',
    description: 'Generating dialogue, music, and SFX',
    icon: <CheckCircle className="h-5 w-5" />,
  },
  [PP.ASSEMBLY_EXPORT]: {
    label: 'Export',
    description: 'Finalizing your video',
    icon: <Download className="h-5 w-5" />,
  },
}

const ContextSidebar: React.FC<ContextSidebarProps> = ({
  phase,
  ideaDocument,
  assets = [],
  progress = 0,
  estimatedTime,
  videoUrl,
  onExport,
  onShare,
  checkpointRequired = false,
  checkpointName,
  onOpenCheckpoint,
  // New props
  shotProgress = {},
  currentOperation,
  activityLog = [],
  totalShots = 8,
  className,
}) => {
  const renderWelcomeGuide = () => (
    <div className="text-center py-8">
      <div className="w-16 h-16 mx-auto mb-4 rounded-full bg-primary-100 dark:bg-primary-900/30 flex items-center justify-center">
        <Sparkles className="h-8 w-8 text-primary-500" />
      </div>
      <h3 className="text-lg font-semibold text-surface-900 dark:text-surface-100 mb-2">
        Welcome to Madnis Media
      </h3>
      <p className="text-sm text-surface-500 dark:text-surface-400 max-w-xs mx-auto">
        Start by describing your video idea. I'll help you bring it to life step by step.
      </p>
    </div>
  )

  const renderCreativeBriefSummary = () => {
    if (!ideaDocument) return null

    return (
      <Card>
        <CardHeader title="Creative Brief" subtitle="Your video concept" />
        <CardBody>
          <div className="space-y-3">
            <div>
              <span className="text-xs font-medium text-surface-500 dark:text-surface-400 uppercase tracking-wide">
                Title
              </span>
              <p className="text-sm text-surface-900 dark:text-surface-100 mt-0.5">
                {ideaDocument.title}
              </p>
            </div>
            <div>
              <span className="text-xs font-medium text-surface-500 dark:text-surface-400 uppercase tracking-wide">
                Logline
              </span>
              <p className="text-sm text-surface-700 dark:text-surface-300 mt-0.5 line-clamp-3">
                {ideaDocument.logline}
              </p>
            </div>
            {ideaDocument.duration && (
              <div className="flex items-center gap-2 text-sm text-surface-600 dark:text-surface-400">
                <Clock className="h-4 w-4" />
                <span>{ideaDocument.duration}</span>
              </div>
            )}
          </div>
        </CardBody>
      </Card>
    )
  }

  const renderAssetGallery = () => {
    if (assets.length === 0) return null

    return (
      <Card>
        <CardHeader
          title="Generated Assets"
          subtitle={`${assets.length} items`}
          action={
            <Badge variant="info" size="sm">
              Phase 2
            </Badge>
          }
        />
        <CardBody>
          <div className="grid grid-cols-2 gap-2">
            {assets.slice(0, 6).map((asset) => (
              <div
                key={asset.id}
                className="aspect-square rounded-lg overflow-hidden bg-surface-100 dark:bg-surface-800"
              >
                {asset.thumbnail_url ? (
                  <img
                    src={asset.thumbnail_url}
                    alt={`Asset ${asset.id}`}
                    className="w-full h-full object-cover"
                  />
                ) : (
                  <div className="w-full h-full flex items-center justify-center">
                    <Image className="h-6 w-6 text-surface-400" />
                  </div>
                )}
              </div>
            ))}
          </div>
          {assets.length > 6 && (
            <p className="text-xs text-surface-500 dark:text-surface-400 text-center mt-2">
              +{assets.length - 6} more assets
            </p>
          )}
        </CardBody>
      </Card>
    )
  }

  const renderCurrentOperation = () => {
    if (!currentOperation) return null

    return (
      <CurrentOperationCard
        operation={currentOperation}
        className="mb-4"
      />
    )
  }

  const renderShotProgress = () => {
    // Show shot progress grid in frame and video generation phases
    if (phase !== PP.FRAME_GENERATION && phase !== PP.VIDEO_GENERATION) return null
    if (Object.keys(shotProgress).length === 0) return null

    return (
      <Card className="mb-4">
        <CardHeader title="Shot Progress" subtitle="Track generation status" />
        <CardBody>
          <ShotProgressGrid
            shots={shotProgress}
            totalShots={totalShots}
          />
        </CardBody>
      </Card>
    )
  }

  const renderActivityFeed = () => {
    if (activityLog.length === 0) return null

    return (
      <Card>
        <CardHeader title="Recent Activity" subtitle={`${activityLog.length} events`} />
        <CardBody>
          <LiveActivityFeed
            activities={activityLog}
            maxItems={5}
          />
        </CardBody>
      </Card>
    )
  }

  const renderPipelineCompact = () => {
    if (!phase) return null

    const phaseInfo = PHASE_INFO[phase]
    const phases: PipelinePhase[] = [
      PP.IDEATION,
      PP.SCRIPT_GENERATION,
      PP.ASSET_GENERATION,
      PP.SHOT_PROMPT_BUILDING,
      PP.FRAME_GENERATION,
      PP.VIDEO_GENERATION,
      PP.AUDIO_PRODUCTION,
      PP.ASSEMBLY_EXPORT,
    ]
    const currentIndex = phases.indexOf(phase)

    return (
      <Card>
        <CardHeader title="Pipeline Progress" subtitle={phaseInfo.description} />
        <CardBody>
          <div className="space-y-4">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-full bg-primary-100 dark:bg-primary-900/30 flex items-center justify-center text-primary-500">
                {phaseInfo.icon}
              </div>
              <div className="flex-1">
                <p className="text-sm font-medium text-surface-900 dark:text-surface-100">
                  {phaseInfo.label}
                </p>
                <p className="text-xs text-surface-500 dark:text-surface-400">
                  {phaseInfo.description}
                </p>
              </div>
            </div>

            <ProgressBar value={progress} showValue size="sm" />

            {estimatedTime && estimatedTime > 0 && (
              <div className="flex items-center gap-1 text-xs text-surface-500 dark:text-surface-400">
                <Clock className="h-3 w-3" />
                <span>~{Math.ceil(estimatedTime / 60)} min remaining</span>
              </div>
            )}

            <div className="flex gap-1 pt-2">
              {phases.map((p, i) => (
                <div
                  key={p}
                  className={cn(
                    'flex-1 h-1.5 rounded-full transition-colors',
                    i < currentIndex
                      ? 'bg-success-500'
                      : i === currentIndex
                      ? 'bg-primary-500'
                      : 'bg-surface-200 dark:bg-surface-700'
                  )}
                />
              ))}
            </div>
          </div>
        </CardBody>
      </Card>
    )
  }

  const renderVideoExport = () => {
    return (
      <div className="space-y-4">
        {videoUrl && (
          <VideoPreview src={videoUrl} title="Final Video" />
        )}
        <Card>
          <CardBody>
            <div className="space-y-3">
              <div className="flex items-center gap-2 text-success-600 dark:text-success-400">
                <CheckCircle className="h-5 w-5" />
                <span className="text-sm font-medium">Video Complete</span>
              </div>
              <p className="text-sm text-surface-500 dark:text-surface-400">
                Your video is ready to export or share.
              </p>
              <div className="flex gap-2">
                <Button
                  variant="primary"
                  size="sm"
                  onClick={onExport}
                  leftIcon={<Download className="h-4 w-4" />}
                  fullWidth
                >
                  Export
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={onShare}
                  leftIcon={<Share2 className="h-4 w-4" />}
                  fullWidth
                >
                  Share
                </Button>
              </div>
            </div>
          </CardBody>
        </Card>
      </div>
    )
  }

  const renderContent = () => {
    if (!phase) {
      return renderWelcomeGuide()
    }

    const isIdeationComplete = phase === PP.SCRIPT_GENERATION ||
      phase === PP.ASSET_GENERATION ||
      phase === PP.SHOT_PROMPT_BUILDING ||
      phase === PP.FRAME_GENERATION ||
      phase === PP.VIDEO_GENERATION ||
      phase === PP.AUDIO_PRODUCTION ||
      phase === PP.ASSEMBLY_EXPORT

    const showAssets = phase !== PP.IDEATION && phase !== PP.SCRIPT_GENERATION

    const showVideo = phase === PP.ASSEMBLY_EXPORT && videoUrl

    return (
      <div className="space-y-4">
        {checkpointRequired && checkpointName && onOpenCheckpoint && (
          <CheckpointInline
            checkpointName={checkpointName}
            message="Review and submit your decision to continue the pipeline."
            onOpen={onOpenCheckpoint}
          />
        )}
        {showVideo ? (
          renderVideoExport()
        ) : (
          <>
            {renderPipelineCompact()}
            {/* New: Current operation card */}
            {renderCurrentOperation()}
            {/* New: Shot progress grid */}
            {renderShotProgress()}
            {isIdeationComplete && renderCreativeBriefSummary()}
            {showAssets && renderAssetGallery()}
            {/* New: Activity feed */}
            {renderActivityFeed()}
          </>
        )}
      </div>
    )
  }

  return (
    <div
      className={cn(
        'h-full overflow-y-auto scrollbar-thin bg-surface-50 dark:bg-dark-bg border-l border-surface-200 dark:border-surface-800 p-4',
        className
      )}
    >
      {renderContent()}
    </div>
  )
}

export { ContextSidebar }
export type { ContextSidebarProps }