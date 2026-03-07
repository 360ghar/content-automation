import React, { useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { Layout } from '../components/layout/Layout'
import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { ProgressBar } from '../components/ui/ProgressBar'
import { Skeleton } from '../components/ui/Skeleton'
import { Tabs, TabsContent } from '../components/ui/Tabs'
import { useProjectDetails } from '../hooks'
import {
  ArtifactInspector,
  type ArtifactInspectorSelection,
  type AssetDetails,
  type PhaseDetails,
  type ProjectDetails,
  type ShotDetails,
  TimelineView,
} from '../components/pipeline'
import {
  AlertCircle,
  ArrowLeft,
  ExternalLink,
  FileText,
  Image,
  Layers,
  PanelRight,
  Sparkles,
  Video,
  X,
} from 'lucide-react'

const STATUS_VARIANTS: Record<string, 'default' | 'success' | 'warning' | 'error' | 'info'> = {
  completed: 'success',
  complete: 'success',
  in_progress: 'info',
  generating: 'info',
  running: 'info',
  pending: 'default',
  failed: 'error',
  warning: 'warning',
}

const StatusBadge: React.FC<{ status: string }> = ({ status }) => (
  <Badge variant={STATUS_VARIANTS[status] || 'default'}>{status}</Badge>
)

const OverviewTab: React.FC<{ data: ProjectDetails }> = ({ data }) => {
  return (
    <div className="space-y-6">
      <Card className="p-6">
        <h3 className="mb-4 flex items-center gap-2 text-lg font-semibold text-surface-800 dark:text-surface-200">
          <Sparkles className="h-5 w-5 text-primary-500" />
          Idea Document
        </h3>
        <div className="space-y-4">
          <div>
            <label className="text-sm font-medium text-surface-500 dark:text-surface-400">Raw Idea</label>
            <p className="mt-1 whitespace-pre-wrap text-surface-700 dark:text-surface-300">{data.ideaDocument.rawIdea}</p>
          </div>
          {data.ideaDocument.clarifications.length > 0 && (
            <div>
              <label className="text-sm font-medium text-surface-500 dark:text-surface-400">Clarifications</label>
              <div className="mt-2 space-y-2">
                {data.ideaDocument.clarifications.map((item, index) => (
                  <div key={`${item.question}-${index}`} className="rounded-2xl bg-surface-50 p-4 dark:bg-surface-800/60">
                    <div className="text-sm font-medium text-surface-700 dark:text-surface-300">Q: {item.question}</div>
                    <div className="mt-1 text-sm text-surface-600 dark:text-surface-400">A: {item.answer}</div>
                  </div>
                ))}
              </div>
            </div>
          )}
          {data.ideaDocument.creativeSummary && (
            <div>
              <label className="text-sm font-medium text-surface-500 dark:text-surface-400">Creative Summary</label>
              <p className="mt-1 text-surface-700 dark:text-surface-300">{data.ideaDocument.creativeSummary}</p>
            </div>
          )}
        </div>
      </Card>

      <Card className="p-6">
        <h3 className="mb-4 flex items-center gap-2 text-lg font-semibold text-surface-800 dark:text-surface-200">
          <FileText className="h-5 w-5 text-primary-500" />
          Creative Brief
        </h3>
        <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
          <div>
            <label className="text-sm font-medium text-surface-500 dark:text-surface-400">Title</label>
            <p className="mt-1 text-surface-700 dark:text-surface-300">{data.creativeBrief.title}</p>
          </div>
          <div>
            <label className="text-sm font-medium text-surface-500 dark:text-surface-400">Logline</label>
            <p className="mt-1 text-surface-700 dark:text-surface-300">{data.creativeBrief.logline}</p>
          </div>
          <div>
            <label className="text-sm font-medium text-surface-500 dark:text-surface-400">Setting</label>
            <p className="mt-1 text-surface-700 dark:text-surface-300">{data.creativeBrief.setting}</p>
          </div>
          <div>
            <label className="text-sm font-medium text-surface-500 dark:text-surface-400">Visual Tone</label>
            <p className="mt-1 text-surface-700 dark:text-surface-300">{data.creativeBrief.visualTone}</p>
          </div>
        </div>
      </Card>

      <Card className="p-6">
        <h3 className="mb-4 flex items-center gap-2 text-lg font-semibold text-surface-800 dark:text-surface-200">
          <Layers className="h-5 w-5 text-primary-500" />
          Generation Statistics
        </h3>
        <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
          <div className="rounded-2xl bg-surface-50 p-4 text-center dark:bg-surface-800/60">
            <div className="text-2xl font-bold text-surface-800 dark:text-surface-200">{data.generationStats.totalAssets}</div>
            <div className="text-sm text-surface-500 dark:text-surface-400">Total Assets</div>
          </div>
          <div className="rounded-2xl bg-surface-50 p-4 text-center dark:bg-surface-800/60">
            <div className="text-2xl font-bold text-success-600 dark:text-success-400">{data.generationStats.successful}</div>
            <div className="text-sm text-surface-500 dark:text-surface-400">Successful</div>
          </div>
          <div className="rounded-2xl bg-surface-50 p-4 text-center dark:bg-surface-800/60">
            <div className="text-2xl font-bold text-error-600 dark:text-error-400">{data.generationStats.failed}</div>
            <div className="text-sm text-surface-500 dark:text-surface-400">Failed</div>
          </div>
          <div className="rounded-2xl bg-surface-50 p-4 text-center dark:bg-surface-800/60">
            <div className="text-2xl font-bold text-primary-600 dark:text-primary-400">{Math.round(data.generationStats.avgQcScore)}</div>
            <div className="text-sm text-surface-500 dark:text-surface-400">Avg QC Score</div>
          </div>
        </div>
      </Card>
    </div>
  )
}

const PhasesTab: React.FC<{
  phases: PhaseDetails[]
  data: ProjectDetails
  selectedArtifactId?: string | null
  onSelectArtifact: (artifactId: string) => void
}> = ({ phases, data, selectedArtifactId, onSelectArtifact }) => {
  return (
    <TimelineView
      phases={phases}
      livePacket={data.livePacket}
      selectedArtifactId={selectedArtifactId}
      onArtifactClick={onSelectArtifact}
    />
  )
}

const AssetCard: React.FC<{
  asset: AssetDetails
  isSelected: boolean
  onSelect: () => void
}> = ({ asset, isSelected, onSelect }) => {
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
        {asset.thumbnail ? (
          <img src={asset.thumbnail} alt={asset.name} className="h-full w-full object-cover" />
        ) : (
          <div className="flex h-full items-center justify-center">
            <Image className="h-8 w-8 text-surface-400 dark:text-surface-600" />
          </div>
        )}
        <div className="absolute right-2 top-2">
          <StatusBadge status={asset.status} />
        </div>
      </div>
      <div className="space-y-1 p-3">
        <div className="truncate font-medium text-surface-800 dark:text-surface-200">{asset.name}</div>
        <div className="text-sm capitalize text-surface-500 dark:text-surface-400">{asset.type.replace(/_/g, ' ')}</div>
        {asset.prompt.positive && (
          <div className="line-clamp-2 text-xs text-surface-500 dark:text-surface-400">{asset.prompt.positive}</div>
        )}
      </div>
    </button>
  )
}

const AssetsTab: React.FC<{
  assets: AssetDetails[]
  selectedId?: string
  onSelect: (assetId: string) => void
}> = ({ assets, selectedId, onSelect }) => {
  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
      {assets.map((asset) => (
        <AssetCard
          key={asset.id}
          asset={asset}
          isSelected={selectedId === asset.id}
          onSelect={() => onSelect(asset.id)}
        />
      ))}
    </div>
  )
}

const ShotCard: React.FC<{
  shot: ShotDetails
  isSelected: boolean
  onSelect: () => void
}> = ({ shot, isSelected, onSelect }) => {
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
        {shot.frameAsset?.thumbnail ? (
          <img src={shot.frameAsset.thumbnail} alt={`Shot ${shot.number}`} className="h-full w-full object-cover" />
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

const ShotsTab: React.FC<{
  shots: ShotDetails[]
  selectedId?: string
  onSelect: (shotId: string) => void
}> = ({ shots, selectedId, onSelect }) => {
  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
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

const ScriptTab: React.FC<{ data: ProjectDetails }> = ({ data }) => {
  const script = data.masterScript

  return (
    <div className="space-y-6">
      <Card className="p-6">
        <h3 className="mb-4 text-lg font-semibold text-surface-800 dark:text-surface-200">Project Metadata</h3>
        <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
          <div>
            <label className="text-sm text-surface-500 dark:text-surface-400">Title</label>
            <p className="font-medium text-surface-800 dark:text-surface-200">{script.metadata?.title || data.projectName}</p>
          </div>
          <div>
            <label className="text-sm text-surface-500 dark:text-surface-400">Genre</label>
            <p className="font-medium text-surface-800 dark:text-surface-200">{script.metadata?.genre || 'N/A'}</p>
          </div>
          <div>
            <label className="text-sm text-surface-500 dark:text-surface-400">Duration</label>
            <p className="font-medium text-surface-800 dark:text-surface-200">{script.metadata?.targetDuration || 0}s</p>
          </div>
          <div>
            <label className="text-sm text-surface-500 dark:text-surface-400">Aspect Ratio</label>
            <p className="font-medium text-surface-800 dark:text-surface-200">{script.metadata?.aspectRatio || '16:9'}</p>
          </div>
        </div>
      </Card>

      {script.styleGuide && (
        <Card className="p-6">
          <h3 className="mb-4 text-lg font-semibold text-surface-800 dark:text-surface-200">Style Guide</h3>
          <div className="space-y-4">
            {script.styleGuide.visualAesthetic && (
              <div>
                <label className="text-sm text-surface-500 dark:text-surface-400">Visual Aesthetic</label>
                <p className="text-surface-700 dark:text-surface-300">{script.styleGuide.visualAesthetic}</p>
              </div>
            )}
          </div>
        </Card>
      )}
    </div>
  )
}

function MobileInspectorDrawer({
  open,
  onClose,
  details,
  selection,
  isPinned,
  onResumeAutoFollow,
}: {
  open: boolean
  onClose: () => void
  details: ProjectDetails
  selection: ArtifactInspectorSelection | null
  isPinned: boolean
  onResumeAutoFollow: () => void
}) {
  if (!open) {
    return null
  }

  return (
    <div className="fixed inset-0 z-50 xl:hidden">
      <button type="button" className="absolute inset-0 bg-black/40" onClick={onClose} aria-label="Close inspector" />
      <div className="absolute inset-x-0 bottom-0 max-h-[82vh] rounded-t-[2rem] border border-surface-200 bg-white p-4 shadow-2xl dark:border-surface-800 dark:bg-surface-900">
        <div className="mb-3 flex items-center justify-between">
          <div className="text-sm font-medium text-surface-600 dark:text-surface-300">Inspector</div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-2 text-surface-500 hover:bg-surface-100 dark:text-surface-400 dark:hover:bg-surface-800"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
        <div className="h-[70vh] overflow-hidden">
          <ArtifactInspector
            details={details}
            selection={selection}
            isPinned={isPinned}
            onResumeAutoFollow={onResumeAutoFollow}
            onClose={onClose}
          />
        </div>
      </div>
    </div>
  )
}

const ProjectDetailsPage: React.FC = () => {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const {
    data: details,
    isLoading,
    error,
    inspectorSelection,
    isInspectorPinned,
    selectInspectorItem,
    resumeInspectorAutoFollow,
  } = useProjectDetails(id)
  const [activeTab, setActiveTab] = useState('phases')
  const [isMobileInspectorOpen, setIsMobileInspectorOpen] = useState(false)

  const handleSelection = (selection: ArtifactInspectorSelection) => {
    selectInspectorItem(selection)
    setIsMobileInspectorOpen(true)
  }

  if (isLoading) {
    return (
      <Layout>
        <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
          <Skeleton className="mb-8 h-10 w-64" />
          <div className="space-y-4">
            <Skeleton className="h-64" />
            <Skeleton className="h-64" />
          </div>
        </div>
      </Layout>
    )
  }

  if (error || !details) {
    return (
      <Layout>
        <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
          <div className="py-16 text-center">
            <AlertCircle className="mx-auto mb-4 h-12 w-12 text-error-500" />
            <h2 className="mb-2 text-xl font-semibold text-surface-800 dark:text-surface-200">Failed to Load Project Details</h2>
            <p className="mb-4 text-surface-600 dark:text-surface-400">{error instanceof Error ? error.message : 'Unknown error occurred'}</p>
            <Button onClick={() => navigate(`/project/${id}/dashboard`)}>Return to Pipeline</Button>
          </div>
        </div>
      </Layout>
    )
  }

  const currentPhaseLabel = details.livePacket.currentPhase
    ? details.livePacket.currentPhase.replace(/_/g, ' ')
    : 'Idle'
  const selectedArtifactId = inspectorSelection?.type === 'artifact' ? inspectorSelection.id : null
  const selectedAssetId = inspectorSelection?.type === 'asset' ? inspectorSelection.id : undefined
  const selectedShotId = inspectorSelection?.type === 'shot' ? inspectorSelection.id : undefined

  return (
    <Layout>
      <div className="mx-auto max-w-[96rem] px-4 py-8 sm:px-6 lg:px-8">
        <div className="mb-6 flex flex-col gap-4 xl:flex-row xl:items-end xl:justify-between">
          <div className="flex items-start gap-4">
            <button
              type="button"
              onClick={() => navigate(`/project/${id}/dashboard`)}
              className="rounded-2xl p-2 text-surface-600 hover:bg-surface-100 dark:text-surface-400 dark:hover:bg-surface-800"
            >
              <ArrowLeft className="h-5 w-5" />
            </button>
            <div>
              <h1 className="text-3xl font-bold tracking-tight text-surface-900 dark:text-surface-100">{details.projectName}</h1>
              <div className="mt-2 flex flex-wrap items-center gap-2 text-sm text-surface-500 dark:text-surface-400">
                <Badge variant="info">Live packet</Badge>
                <span>{currentPhaseLabel}</span>
                <span>•</span>
                <span>{details.livePacket.artifacts.length} artifacts</span>
                <span>•</span>
                <span>{details.livePacket.liveGenerations.length} active items</span>
              </div>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <div className="min-w-[14rem]">
              <ProgressBar value={details.livePacket.overallProgress} showValue label="Pipeline progress" />
            </div>
            <Button variant="outline" onClick={() => navigate(`/project/${id}`)}>
              <ExternalLink className="mr-2 h-4 w-4" />
              View Project
            </Button>
            <Button variant="ghost" className="xl:hidden" onClick={() => setIsMobileInspectorOpen(true)}>
              <PanelRight className="mr-2 h-4 w-4" />
              Open Inspector
            </Button>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-6 xl:grid-cols-[minmax(0,1.45fr)_26rem]">
          <div className="min-w-0">
            <Tabs
              value={activeTab}
              onChange={setActiveTab}
              className="space-y-6"
              items={[
                { value: 'phases', label: `Phases (${details.phases.length})` },
                { value: 'assets', label: `Assets (${details.assets.length})` },
                { value: 'shots', label: `Shots (${details.shots.length})` },
                { value: 'overview', label: 'Overview' },
                { value: 'script', label: 'Script' },
              ]}
            >
              <TabsContent value="phases">
                <PhasesTab
                  phases={details.phases}
                  data={details}
                  selectedArtifactId={selectedArtifactId}
                  onSelectArtifact={(artifactId) => handleSelection({ type: 'artifact', id: artifactId })}
                />
              </TabsContent>

              <TabsContent value="assets">
                <AssetsTab
                  assets={details.assets}
                  selectedId={selectedAssetId}
                  onSelect={(assetId) => handleSelection({ type: 'asset', id: assetId })}
                />
              </TabsContent>

              <TabsContent value="shots">
                <ShotsTab
                  shots={details.shots}
                  selectedId={selectedShotId}
                  onSelect={(shotId) => handleSelection({ type: 'shot', id: shotId })}
                />
              </TabsContent>

              <TabsContent value="overview">
                <OverviewTab data={details} />
              </TabsContent>

              <TabsContent value="script">
                <ScriptTab data={details} />
              </TabsContent>
            </Tabs>
          </div>

          <div className="hidden xl:block">
            <div className="sticky top-6 h-[calc(100vh-6rem)]">
              <ArtifactInspector
                details={details}
                selection={inspectorSelection}
                isPinned={isInspectorPinned}
                onResumeAutoFollow={resumeInspectorAutoFollow}
              />
            </div>
          </div>
        </div>
      </div>

      <MobileInspectorDrawer
        open={isMobileInspectorOpen}
        onClose={() => setIsMobileInspectorOpen(false)}
        details={details}
        selection={inspectorSelection}
        isPinned={isInspectorPinned}
        onResumeAutoFollow={resumeInspectorAutoFollow}
      />
    </Layout>
  )
}

export default ProjectDetailsPage
