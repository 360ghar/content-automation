import React, { useCallback, useRef, useState } from 'react'
import { Tabs, TabsContent } from '@/components/ui/Tabs'
import { InlineEditModal } from '@/components/ui/InlineEditModal'
import { toast } from '@/stores/uiStore'
import {
  type ArtifactInspectorSelection,
  ShotsTab,
  PromptsTab,
  AssetsTab,
  AudioTab,
  ActivityLogTab,
  type Shot,
  type Asset,
  type Prompt,
  type ActivityEvent,
  type Phase,
} from '@/components/pipeline'
import { pipelineService } from '@/services/pipelineService'
import { assetService } from '@/services/assetService'
import type { PipelinePhase } from '@/types'

interface MonitorModeProps {
  projectId: string | undefined
  shots: Shot[]
  assets: Asset[]
  prompts: Prompt[]
  audioTracks: unknown[]
  activities: ActivityEvent[]
  currentlyGenerating: Shot[]
  generatingProgress: number
  estimatedTimeRemaining: number
  onInvalidateQueries: () => void
  onRetryPhase: (phase: PipelinePhase) => Promise<void>
  currentPhase: Phase | null
  onSelectInspectorItem?: (selection: ArtifactInspectorSelection) => void
}

export const MonitorMode: React.FC<MonitorModeProps> = ({
  projectId,
  shots,
  assets,
  prompts,
  audioTracks,
  activities,
  currentlyGenerating,
  generatingProgress,
  estimatedTimeRemaining,
  onInvalidateQueries,
  onRetryPhase,
  currentPhase,
  onSelectInspectorItem,
}) => {
  const [activeTab, setActiveTab] = useState('shots')
  const [promptEditModalOpen, setPromptEditModalOpen] = useState(false)
  const pendingEditPromptRef = useRef<Prompt | null>(null)

  const getActionErrorMessage = (error: unknown, fallback: string) => (
    error instanceof Error ? error.message : fallback
  )

  const handlePromptEdit = useCallback((prompt: Prompt) => {
    if (!projectId || prompt.editable === false) return
    pendingEditPromptRef.current = prompt
    setPromptEditModalOpen(true)
  }, [projectId])

  const handlePromptEditConfirm = useCallback(async (text: string) => {
    const prompt = pendingEditPromptRef.current
    if (!projectId || !prompt) return
    if (!text || text === prompt.text.trim()) return
    try {
      await pipelineService.updatePrompt(projectId, prompt.id, { text })
      onInvalidateQueries()
    } catch (error) {
      toast.error(
        'Prompt Update Failed',
        getActionErrorMessage(error, 'Failed to save prompt changes.')
      )
    }
  }, [projectId, onInvalidateQueries])

  const handleAssetReplacement = useCallback(async (asset: Asset) => {
    if (!projectId) return

    const input = document.createElement('input')
    input.type = 'file'
    input.accept = 'image/*,video/*,audio/*'
    input.onchange = async () => {
      const file = input.files?.[0]
      if (!file) return
      try {
        await assetService.replaceAsset(projectId, asset.id, file)
        onInvalidateQueries()
      } catch (error) {
        toast.error(
          'Asset Update Failed',
          getActionErrorMessage(error, 'Failed to replace the selected asset.')
        )
      }
    }
    input.click()
  }, [projectId, onInvalidateQueries])

  const tabItems = [
    { value: 'shots', label: `Shots (${shots.length})` },
    { value: 'prompts', label: `Prompts (${prompts.length})` },
    { value: 'assets', label: `Assets (${assets.length})` },
    { value: 'activity', label: 'Activity' },
  ]

  if (audioTracks.length > 0) {
    tabItems.splice(3, 0, { value: 'audio', label: `Audio (${audioTracks.length})` })
  }

  return (
    <>
      <div className="flex-1 overflow-auto">
        <Tabs
          value={activeTab}
          onChange={setActiveTab}
          className="h-full"
          items={tabItems}
        >
          <TabsContent value="shots" className="h-full overflow-auto p-6">
            <ShotsTab
              shots={shots}
              currentlyGenerating={currentlyGenerating}
              generatingProgress={generatingProgress}
              estimatedTimeRemaining={estimatedTimeRemaining}
              onShotClick={(shot) => onSelectInspectorItem?.({ type: 'shot', id: shot.id })}
            />
          </TabsContent>

          <TabsContent value="prompts" className="h-full overflow-auto p-6">
            <PromptsTab
              prompts={prompts}
              onEdit={handlePromptEdit}
            />
          </TabsContent>

          <TabsContent value="assets" className="h-full overflow-auto p-6">
            <AssetsTab
              assets={assets}
              onViewDetails={(asset) => onSelectInspectorItem?.({ type: 'asset', id: asset.id })}
              onEdit={handleAssetReplacement}
            />
          </TabsContent>

          {audioTracks.length > 0 && (
            <TabsContent value="audio" className="h-full overflow-auto p-6">
              <AudioTab
                tracks={audioTracks as never[]}
                onRegenerate={() => {
                  if (currentPhase) {
                    void onRetryPhase(currentPhase.id as PipelinePhase)
                  }
                }}
              />
            </TabsContent>
          )}

          <TabsContent value="activity" className="h-full overflow-auto p-6">
            <ActivityLogTab activities={activities} />
          </TabsContent>
        </Tabs>
      </div>
      <InlineEditModal
        open={promptEditModalOpen}
        onClose={() => setPromptEditModalOpen(false)}
        onConfirm={handlePromptEditConfirm}
        title="Edit Prompt"
        description="Modify the generation prompt text."
        label="Prompt text"
        initialValue={pendingEditPromptRef.current?.text ?? ''}
        confirmLabel="Save"
        rows={6}
      />
    </>
  )
}
