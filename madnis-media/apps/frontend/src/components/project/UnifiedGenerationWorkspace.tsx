import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { PipelineStatus } from '@madnis-media/shared'

import { ChatInput } from '../chat'
import type { ArtifactInspectorSelection } from '../pipeline/types'
import { ErrorBoundary } from '../ui/ErrorBoundary'
import { Tabs, TabsContent } from '../ui/Tabs'
import type {
  GenerationWorkspaceStage,
  ProjectWorkspaceModel,
  WorkspaceConnectionStatus,
  WorkspaceTimelineEntry,
} from '@/features/workspace/model/types'
import { GenerationStageHeader } from './GenerationStageHeader'
import { GenerationNodeList, StageRail } from './GenerationNodeList'
import { WorkspaceInspector, ChatDrawer, ChatToggleButton } from './GenerationSidebar'
import { WorkspaceTimeline } from './WorkspaceTimeline'

interface UnifiedGenerationWorkspaceProps {
  projectId?: string
  projectName: string
  workspace: ProjectWorkspaceModel
  connectionStatus: WorkspaceConnectionStatus
  checkpointPhase: string | null
  pipelineStatus: PipelineStatus | null
  isPaused: boolean
  isUpdatingPipelineState: boolean
  isExporting?: boolean
  isChatBusy: boolean
  inspectorSelection: ArtifactInspectorSelection | null
  isInspectorPinned: boolean
  onSelectInspectorItem: (selection: ArtifactInspectorSelection) => void
  onResumeInspectorAutoFollow: () => void
  onSendMessage: (content: string) => Promise<void> | void
  onRegenerateMessage?: (messageId: string) => Promise<void> | void
  onApproveCheckpoint?: () => void
  onRequestCheckpointChanges?: () => void
  onPauseResume?: () => void
  onShare?: () => void
  onExport?: () => void
}

function chatEntriesForDrawer(entries: WorkspaceTimelineEntry[]) {
  return entries.filter((entry) =>
    entry.type === 'chat_message' ||
    entry.type === 'clarification_card' ||
    entry.type === 'brief_card'
  )
}

export const UnifiedGenerationWorkspace: React.FC<UnifiedGenerationWorkspaceProps> = ({
  projectId,
  projectName,
  workspace,
  connectionStatus,
  checkpointPhase,
  pipelineStatus,
  isPaused,
  isUpdatingPipelineState,
  isExporting = false,
  isChatBusy,
  inspectorSelection,
  isInspectorPinned,
  onSelectInspectorItem,
  onResumeInspectorAutoFollow,
  onSendMessage,
  onRegenerateMessage,
  onApproveCheckpoint,
  onRequestCheckpointChanges,
  onPauseResume,
  onShare,
  onExport,
}) => {
  const [showTrace, setShowTrace] = useState(false)
  const [chatOpen, setChatOpen] = useState(!projectId)
  const [mobileTab, setMobileTab] = useState<'live' | 'inspect' | 'chat'>('live')
  const [collapsedStages, setCollapsedStages] = useState<Record<string, boolean>>({})

  // Mobile tab unread badges: track content lengths when tab was last viewed
  const tabSnapshotRef = useRef({ live: 0, inspect: 0, chat: 0 })
  const stageNodeCount = workspace.generation.stages.reduce((n, s) => n + s.nodes.length, 0)
  const chatCount = workspace.timeline.length
  const inspectCount = workspace.details?.assets?.length ?? 0

  useEffect(() => {
    // When the active tab changes, snapshot its current count
    if (mobileTab === 'live') tabSnapshotRef.current.live = stageNodeCount
    else if (mobileTab === 'inspect') tabSnapshotRef.current.inspect = inspectCount
    else if (mobileTab === 'chat') tabSnapshotRef.current.chat = chatCount
  }, [mobileTab, stageNodeCount, inspectCount, chatCount])

  const hasUnread = useCallback((tab: 'live' | 'inspect' | 'chat') => {
    if (tab === mobileTab) return false
    if (tab === 'live') return stageNodeCount > tabSnapshotRef.current.live
    if (tab === 'inspect') return inspectCount > tabSnapshotRef.current.inspect
    return chatCount > tabSnapshotRef.current.chat
  }, [mobileTab, stageNodeCount, inspectCount, chatCount])

  useEffect(() => {
    if (!projectId) {
      setChatOpen(true)
    }
  }, [projectId])

  const chatEntries = useMemo(
    () => chatEntriesForDrawer(workspace.timeline),
    [workspace.timeline]
  )

  const toggleStage = (stageId: GenerationWorkspaceStage['id']) => {
    setCollapsedStages((current) => ({
      ...current,
      [stageId]: !(current[stageId] ?? workspace.generation.stages.find((stage) => stage.id === stageId)?.defaultCollapsed ?? false),
    }))
  }

  return (
    <div className="flex h-[calc(100vh-4rem)] flex-col overflow-hidden bg-[radial-gradient(circle_at_top_left,_rgba(56,189,248,0.10),_transparent_32%),radial-gradient(circle_at_top_right,_rgba(245,158,11,0.08),_transparent_28%)]">
      <GenerationStageHeader
        projectName={projectName}
        connectionStatus={connectionStatus}
        generation={workspace.generation}
        pipelineStatus={pipelineStatus}
        checkpointPhase={checkpointPhase}
        pipelineProgress={Number(workspace.pipeline?.progress || 0)}
        isPaused={isPaused}
        isUpdatingPipelineState={isUpdatingPipelineState}
        isExporting={isExporting}
        showTrace={showTrace}
        onToggleTrace={() => setShowTrace((current) => !current)}
        onOpenChat={() => setChatOpen(true)}
        onShare={onShare}
        onPauseResume={onPauseResume}
        onExport={onExport}
      />

      {/* Mobile tabs */}
      <div className="xl:hidden border-b border-surface-200 px-4 py-3 dark:border-surface-800">
        <Tabs
          value={mobileTab}
          onChange={(value) => setMobileTab(value as 'live' | 'inspect' | 'chat')}
          variant="pills"
          items={[
            { value: 'live', label: hasUnread('live') ? 'Live \u2022' : 'Live' },
            { value: 'inspect', label: hasUnread('inspect') ? 'Inspect \u2022' : 'Inspect' },
            { value: 'chat', label: hasUnread('chat') ? 'Chat \u2022' : 'Chat' },
          ]}
        >
          <TabsContent value="live" className="mt-4 h-[calc(100vh-13rem)] overflow-y-auto pb-8">
            <div className="space-y-4">
              <ErrorBoundary fallback={<div className="p-4 text-center text-surface-500">Failed to render stage rail.</div>}>
                <StageRail
                  stages={workspace.generation.stages}
                  activeNodeId={workspace.generation.activeNodeId}
                  onStageToggle={toggleStage}
                />
              </ErrorBoundary>
              <GenerationNodeList
                stages={workspace.generation.stages}
                activeNodeId={workspace.generation.activeNodeId}
                showTrace={showTrace}
                collapsedStages={collapsedStages}
                onToggleStage={toggleStage}
                onSelectInspectorItem={onSelectInspectorItem}
                onApproveCheckpoint={onApproveCheckpoint}
                onRequestCheckpointChanges={onRequestCheckpointChanges}
              />
            </div>
          </TabsContent>
          <TabsContent value="inspect" className="mt-4 h-[calc(100vh-13rem)] overflow-y-auto pb-8">
            <ErrorBoundary fallback={<div className="p-4 text-center text-surface-500">Failed to render inspector.</div>}>
              <WorkspaceInspector
                workspace={workspace}
                inspectorSelection={inspectorSelection}
                isInspectorPinned={isInspectorPinned}
                onResumeInspectorAutoFollow={onResumeInspectorAutoFollow}
              />
            </ErrorBoundary>
          </TabsContent>
          <TabsContent value="chat" className="mt-4 h-[calc(100vh-13rem)] overflow-y-auto pb-8">
            <div className="space-y-4">
              <WorkspaceTimeline
                projectId={projectId}
                entries={chatEntries}
                onRegenerateMessage={onRegenerateMessage}
                onSendSuggestion={(content) => {
                  void onSendMessage(content)
                }}
                onApproveCheckpoint={onApproveCheckpoint}
                onRequestCheckpointChanges={onRequestCheckpointChanges}
              />
              <ChatInput
                onSend={onSendMessage}
                disabled={isChatBusy}
                placeholder="Add direction, answer questions, or request changes..."
              />
            </div>
          </TabsContent>
        </Tabs>
      </div>

      {/* Desktop 3-column layout */}
      <div className="hidden min-h-0 flex-1 xl:grid xl:grid-cols-[260px_minmax(0,1fr)_420px] xl:gap-5 xl:px-4 xl:py-5">
        <div className="min-h-0 overflow-y-auto pb-8">
          <ErrorBoundary fallback={<div className="p-4 text-center text-surface-500">Failed to render stage rail.</div>}>
            <StageRail
              stages={workspace.generation.stages}
              activeNodeId={workspace.generation.activeNodeId}
              onStageToggle={toggleStage}
            />
          </ErrorBoundary>
        </div>
        <div className="min-h-0 overflow-y-auto pb-28">
          <GenerationNodeList
            stages={workspace.generation.stages}
            activeNodeId={workspace.generation.activeNodeId}
            showTrace={showTrace}
            collapsedStages={collapsedStages}
            onToggleStage={toggleStage}
            onSelectInspectorItem={onSelectInspectorItem}
            onApproveCheckpoint={onApproveCheckpoint}
            onRequestCheckpointChanges={onRequestCheckpointChanges}
          />
        </div>
        <div className="min-h-0 overflow-y-auto pb-8">
          <ErrorBoundary fallback={<div className="p-4 text-center text-surface-500">Failed to render inspector.</div>}>
            <WorkspaceInspector
              workspace={workspace}
              inspectorSelection={inspectorSelection}
              isInspectorPinned={isInspectorPinned}
              onResumeInspectorAutoFollow={onResumeInspectorAutoFollow}
            />
          </ErrorBoundary>
        </div>
      </div>

      {/* Chat drawer (desktop overlay) */}
      <ChatDrawer
        projectId={projectId}
        chatOpen={chatOpen}
        chatEntries={chatEntries}
        isChatBusy={isChatBusy}
        onClose={() => setChatOpen(false)}
        onSendMessage={onSendMessage}
        onRegenerateMessage={onRegenerateMessage}
        onApproveCheckpoint={onApproveCheckpoint}
        onRequestCheckpointChanges={onRequestCheckpointChanges}
      />

      {/* Chat open button (desktop, shown when drawer is closed) */}
      <ChatToggleButton chatOpen={chatOpen} onOpenChat={() => setChatOpen(true)} />
    </div>
  )
}

export default UnifiedGenerationWorkspace
