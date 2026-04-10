import React, { useRef, useState } from 'react'
import { Card } from '@/components/ui/Card'
import { Badge } from '@/components/ui/Badge'
import { Button } from '@/components/ui/Button'
import { Modal, ModalBody, ModalFooter } from '@/components/ui/Modal'
import { Textarea } from '@/components/ui/Textarea'
import { Tabs, TabsContent } from '@/components/ui/Tabs'
import {
  TimelineView,
  ArtifactInspector,
  type ArtifactInspectorSelection,
  type PhaseDetails,
  type ProjectDetails,
} from '@/components/pipeline'
import { toast } from '@/stores/uiStore'
import { assetService } from '@/services/assetService'
import { pipelineService, type PromptContract } from '@/services/pipelineService'
import { Sparkles, FileText, Layers } from 'lucide-react'
import { ReviewShotGrid } from './ReviewShotGrid'
import { ReviewAssetPanel } from './ReviewAssetPanel'

const OverviewTab: React.FC<{ data: ProjectDetails }> = ({ data }) => {
  return (
    <div className="space-y-6 p-6">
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
    <div className="p-6">
      <TimelineView
        phases={phases}
        livePacket={data.livePacket}
        selectedArtifactId={selectedArtifactId}
        onArtifactClick={onSelectArtifact}
      />
    </div>
  )
}

const ScriptTab: React.FC<{ data: ProjectDetails }> = ({ data }) => {
  const script = data.masterScript

  return (
    <div className="space-y-6 p-6">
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

interface ReviewModeProps {
  projectId?: string
  projectDetails: ProjectDetails | null
  prompts: PromptContract[]
  isLoading: boolean
  inspectorSelection: ArtifactInspectorSelection | null
  isInspectorPinned: boolean
  onSelectInspectorItem: (selection: ArtifactInspectorSelection) => void
  onResumeInspectorAutoFollow: () => void
  onInvalidateQueries: () => void
  checkpointPhase?: string | null
  onApproveCheckpoint?: () => void
  onRequestCheckpointChanges?: () => void
}

export const ReviewMode: React.FC<ReviewModeProps> = ({
  projectId,
  projectDetails,
  prompts,
  isLoading,
  inspectorSelection,
  isInspectorPinned,
  onSelectInspectorItem,
  onResumeInspectorAutoFollow,
  onInvalidateQueries,
  checkpointPhase,
  onApproveCheckpoint,
  onRequestCheckpointChanges,
}) => {
  const [activeTab, setActiveTab] = useState('phases')
  const [isMobileInspectorOpen, setIsMobileInspectorOpen] = useState(false)
  const [promptEditOpen, setPromptEditOpen] = useState(false)
  const [editPromptText, setEditPromptText] = useState('')
  const [editNegativePrompt, setEditNegativePrompt] = useState('')
  const isSubmittingRef = useRef(false)

  if (isLoading || !projectDetails) {
    return (
      <div className="flex-1 flex items-center justify-center">
        <div className="text-surface-500 dark:text-surface-400">Loading project details...</div>
      </div>
    )
  }

  const selectedArtifactId = inspectorSelection?.type === 'artifact' ? inspectorSelection.id : null
  const selectedAssetId = inspectorSelection?.type === 'asset' ? inspectorSelection.id : undefined
  const selectedShotId = inspectorSelection?.type === 'shot' ? inspectorSelection.id : undefined
  const selectedAsset = selectedAssetId
    ? projectDetails.assets.find((asset) => asset.id === selectedAssetId)
    : null
  const selectedShot = selectedShotId
    ? projectDetails.shots.find((shot) => shot.id === selectedShotId)
    : null
  const selectedPrompt = selectedShot
    ? prompts.find(
        (prompt) =>
          prompt.shot_id === selectedShot.id || prompt.entity_id === selectedShot.id
      ) || null
    : null

  const handleSelection = (selection: ArtifactInspectorSelection) => {
    onSelectInspectorItem(selection)
    setIsMobileInspectorOpen(true)
  }

  const getErrorMessage = (error: unknown, fallback: string) =>
    error instanceof Error ? error.message : fallback

  const handleApproveAsset = async () => {
    if (!selectedAsset) return
    try {
      await assetService.approveAsset(selectedAsset.id)
      toast.success('Asset Approved', selectedAsset.name)
      onInvalidateQueries()
    } catch (error) {
      toast.error('Asset Approval Failed', getErrorMessage(error, 'Failed to approve asset.'))
    }
  }

  const handleReplaceAsset = async () => {
    if (!projectId || !selectedAsset) return
    try {
      const input = document.createElement('input')
      input.type = 'file'
      input.accept = 'image/*,video/*,audio/*'
      input.onchange = async () => {
        const file = input.files?.[0]
        if (!file) return
        try {
          await assetService.replaceAsset(projectId, selectedAsset.id, file)
          toast.success('Asset Updated', selectedAsset.name)
          onInvalidateQueries()
        } catch (error) {
          toast.error(
            'Asset Update Failed',
            getErrorMessage(error, 'Failed to replace asset.')
          )
        }
      }
      input.click()
    } catch (error) {
      toast.error(
        'File Selection Failed',
        getErrorMessage(error, 'Could not open file picker.')
      )
    }
  }

  const handleEditPrompt = () => {
    if (!projectId || !selectedPrompt || selectedPrompt.editable === false) return
    setEditPromptText(selectedPrompt.text)
    setEditNegativePrompt(selectedPrompt.negative_prompt || '')
    setPromptEditOpen(true)
  }

  const handlePromptEditConfirm = async () => {
    if (!projectId || !selectedPrompt) return
    if (isSubmittingRef.current) return
    isSubmittingRef.current = true
    setPromptEditOpen(false)
    try {
      await pipelineService.updatePrompt(projectId, selectedPrompt.id, {
        text: editPromptText.trim() || selectedPrompt.text,
        negative_prompt: editNegativePrompt.trim() || undefined,
      })
      toast.success('Prompt Updated', 'Review surface changes saved.')
      onInvalidateQueries()
    } catch (error) {
      toast.error(
        'Prompt Update Failed',
        getErrorMessage(error, 'Failed to update prompt.')
      )
    } finally {
      isSubmittingRef.current = false
    }
  }

  const tabItems = [
    { value: 'phases', label: `Phases (${projectDetails.phases.length})` },
    { value: 'assets', label: `Assets (${projectDetails.assets.length})` },
    { value: 'shots', label: `Shots (${projectDetails.shots.length})` },
    { value: 'overview', label: 'Overview' },
    { value: 'script', label: 'Script' },
  ]

  return (
    <div className="flex-1 flex overflow-hidden">
      <div className="flex-1 min-w-0 overflow-auto">
        <div className="border-b border-surface-200 px-6 py-4 dark:border-surface-800">
          <div className="flex flex-wrap items-center gap-2">
            {checkpointPhase && (
              <>
                <Badge variant="warning">Checkpoint: {checkpointPhase.replace(/_/g, ' ')}</Badge>
                <Button variant="primary" size="sm" onClick={onApproveCheckpoint}>
                  Approve Checkpoint
                </Button>
                <Button variant="secondary" size="sm" onClick={onRequestCheckpointChanges}>
                  Request Changes
                </Button>
              </>
            )}
            {selectedAsset && (
              <>
                <Badge variant="default">Selected asset</Badge>
                <Button variant="primary" size="sm" onClick={() => void handleApproveAsset()}>
                  Approve Asset
                </Button>
                <Button variant="secondary" size="sm" onClick={() => void handleReplaceAsset()}>
                  Replace Asset
                </Button>
              </>
            )}
            {selectedShot && (
              <>
                <Badge variant="default">Selected shot</Badge>
                {selectedPrompt?.editable !== false && (
                  <Button variant="ghost" size="sm" onClick={() => void handleEditPrompt()}>
                    Edit Prompt
                  </Button>
                )}
              </>
            )}
            {!checkpointPhase && !selectedAsset && !selectedShot && (
              <span className="text-sm text-surface-500 dark:text-surface-400">
                Select a phase artifact, asset, or shot to review and act on it.
              </span>
            )}
          </div>
        </div>
        <Tabs
          value={activeTab}
          onChange={setActiveTab}
          className="h-full"
          items={tabItems}
        >
          <TabsContent value="phases" className="h-full overflow-auto">
            <PhasesTab
              phases={projectDetails.phases}
              data={projectDetails}
              selectedArtifactId={selectedArtifactId}
              onSelectArtifact={(artifactId) => handleSelection({ type: 'artifact', id: artifactId })}
            />
          </TabsContent>

          <TabsContent value="assets" className="h-full overflow-auto">
            <ReviewAssetPanel
              assets={projectDetails.assets}
              selectedId={selectedAssetId}
              onSelect={(assetId) => handleSelection({ type: 'asset', id: assetId })}
            />
          </TabsContent>

          <TabsContent value="shots" className="h-full overflow-auto">
            <ReviewShotGrid
              shots={projectDetails.shots}
              selectedId={selectedShotId}
              onSelect={(shotId) => handleSelection({ type: 'shot', id: shotId })}
            />
          </TabsContent>

          <TabsContent value="overview" className="h-full overflow-auto">
            <OverviewTab data={projectDetails} />
          </TabsContent>

          <TabsContent value="script" className="h-full overflow-auto">
            <ScriptTab data={projectDetails} />
          </TabsContent>
        </Tabs>
      </div>

      {/* Desktop Inspector */}
      <div className="hidden xl:block w-[26rem] flex-shrink-0 border-l border-surface-200 dark:border-surface-800 overflow-auto">
        <div className="sticky top-0 h-full">
          <ArtifactInspector
            details={projectDetails}
            selection={inspectorSelection}
            isPinned={isInspectorPinned}
            onResumeAutoFollow={onResumeInspectorAutoFollow}
          />
        </div>
      </div>

      {/* Mobile Inspector Drawer */}
      {isMobileInspectorOpen && (
        <div className="fixed inset-0 z-50 xl:hidden">
          <button
            type="button"
            className="absolute inset-0 bg-black/40"
            onClick={() => setIsMobileInspectorOpen(false)}
            aria-label="Close inspector"
          />
          <div className="absolute inset-x-0 bottom-0 max-h-[82vh] rounded-t-[2rem] border border-surface-200 bg-white p-4 shadow-2xl dark:border-surface-800 dark:bg-surface-900">
            <div className="mb-3 flex items-center justify-between">
              <div className="text-sm font-medium text-surface-600 dark:text-surface-300">Inspector</div>
              <button
                type="button"
                onClick={() => setIsMobileInspectorOpen(false)}
                className="rounded-lg p-2 text-surface-500 hover:bg-surface-100 dark:text-surface-400 dark:hover:bg-surface-800"
              >
                ✕
              </button>
            </div>
            <div className="h-[70vh] overflow-hidden">
              <ArtifactInspector
                details={projectDetails}
                selection={inspectorSelection}
                isPinned={isInspectorPinned}
                onResumeAutoFollow={onResumeInspectorAutoFollow}
                onClose={() => setIsMobileInspectorOpen(false)}
              />
            </div>
          </div>
        </div>
      )}
      <Modal
        open={promptEditOpen}
        onClose={() => setPromptEditOpen(false)}
        title="Edit Prompt"
        description="Modify the generation prompt and optional negative prompt."
        size="lg"
      >
        <ModalBody className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-surface-700 dark:text-surface-300 mb-1.5">
              Prompt text
            </label>
            <Textarea
              value={editPromptText}
              onChange={(e) => setEditPromptText(e.target.value)}
              rows={5}
              className="w-full"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-surface-700 dark:text-surface-300 mb-1.5">
              Negative prompt (optional)
            </label>
            <Textarea
              value={editNegativePrompt}
              onChange={(e) => setEditNegativePrompt(e.target.value)}
              rows={3}
              placeholder="Things to avoid in generation..."
              className="w-full"
            />
          </div>
        </ModalBody>
        <ModalFooter>
          <Button variant="ghost" size="sm" onClick={() => setPromptEditOpen(false)}>
            Cancel
          </Button>
          <Button
            variant="primary"
            size="sm"
            onClick={handlePromptEditConfirm}
            disabled={!editPromptText.trim()}
          >
            Save
          </Button>
        </ModalFooter>
      </Modal>
    </div>
  )
}
