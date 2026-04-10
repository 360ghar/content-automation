import React from 'react'
import { PanelRight } from 'lucide-react'

import { ChatInput } from '../chat'
import { ArtifactInspector } from '../pipeline'
import type { ArtifactInspectorSelection } from '../pipeline/types'
import { Button } from '../ui/Button'
import { Card } from '../ui/Card'
import { cn } from '../../lib/utils'
import type {
  ProjectWorkspaceModel,
  WorkspaceTimelineEntry,
} from '@/features/workspace/model/types'
import { WorkspaceTimeline } from './WorkspaceTimeline'

/* ------------------------------------------------------------------ */
/*  WorkspaceInspector                                                 */
/* ------------------------------------------------------------------ */

export interface WorkspaceInspectorProps {
  workspace: ProjectWorkspaceModel
  inspectorSelection: ArtifactInspectorSelection | null
  isInspectorPinned: boolean
  onResumeInspectorAutoFollow: () => void
}

export const WorkspaceInspector: React.FC<WorkspaceInspectorProps> = ({
  workspace,
  inspectorSelection,
  isInspectorPinned,
  onResumeInspectorAutoFollow,
}) => {
  if (!workspace.details) {
    return (
      <Card className="flex h-full min-h-[24rem] items-center justify-center border-surface-200/80 bg-white/80 text-center shadow-[0_24px_60px_-42px_rgba(15,23,42,0.45)] backdrop-blur dark:border-surface-800 dark:bg-surface-950/70">
        <div className="max-w-sm px-8">
          <div className="text-lg font-semibold text-surface-900 dark:text-surface-100">
            Inspector ready
          </div>
          <div className="mt-2 text-sm text-surface-500 dark:text-surface-400">
            Streaming artifacts, shots, and assets will appear here as the run progresses.
          </div>
        </div>
      </Card>
    )
  }

  return (
    <ArtifactInspector
      details={workspace.details}
      selection={inspectorSelection}
      isPinned={isInspectorPinned}
      onResumeAutoFollow={onResumeInspectorAutoFollow}
    />
  )
}

/* ------------------------------------------------------------------ */
/*  ChatDrawer                                                         */
/* ------------------------------------------------------------------ */

export interface ChatDrawerProps {
  projectId?: string
  chatOpen: boolean
  chatEntries: WorkspaceTimelineEntry[]
  isChatBusy: boolean
  onClose: () => void
  onSendMessage: (content: string) => Promise<void> | void
  onRegenerateMessage?: (messageId: string) => Promise<void> | void
  onApproveCheckpoint?: () => void
  onRequestCheckpointChanges?: () => void
}

export const ChatDrawer: React.FC<ChatDrawerProps> = ({
  projectId,
  chatOpen,
  chatEntries,
  isChatBusy,
  onClose,
  onSendMessage,
  onRegenerateMessage,
  onApproveCheckpoint,
  onRequestCheckpointChanges,
}) => {
  return (
    <div
      className={cn(
        'fixed bottom-4 right-4 z-40 hidden w-[min(34rem,calc(100vw-2rem))] overflow-hidden rounded-[2rem] border border-surface-200 bg-white shadow-[0_32px_90px_-50px_rgba(15,23,42,0.8)] transition-all xl:block dark:border-surface-800 dark:bg-surface-950',
        chatOpen ? 'translate-y-0 opacity-100' : 'pointer-events-none translate-y-6 opacity-0'
      )}
    >
      <div className="flex items-center justify-between border-b border-surface-200 px-5 py-4 dark:border-surface-800">
        <div>
          <div className="text-xs uppercase tracking-[0.24em] text-surface-500 dark:text-surface-400">
            Chat
          </div>
          <div className="mt-1 text-base font-semibold text-surface-900 dark:text-surface-100">
            Instructions & Clarifications
          </div>
        </div>
        <Button variant="ghost" size="sm" onClick={onClose}>
          Close
        </Button>
      </div>
      <div className="max-h-[28rem] overflow-y-auto px-4 py-4">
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
      </div>
      <div className="border-t border-surface-200 p-4 dark:border-surface-800">
        <ChatInput
          onSend={onSendMessage}
          disabled={isChatBusy}
          placeholder="Add direction, answer questions, or request changes..."
        />
      </div>
    </div>
  )
}

/* ------------------------------------------------------------------ */
/*  ChatToggleButton                                                   */
/* ------------------------------------------------------------------ */

export interface ChatToggleButtonProps {
  chatOpen: boolean
  onOpenChat: () => void
}

export const ChatToggleButton: React.FC<ChatToggleButtonProps> = ({
  chatOpen,
  onOpenChat,
}) => {
  if (chatOpen) return null

  return (
    <div className="fixed bottom-4 right-4 z-30 hidden xl:block">
      <Button variant="primary" onClick={onOpenChat}>
        <PanelRight className="mr-2 h-4 w-4" />
        Open Chat
      </Button>
    </div>
  )
}

export default WorkspaceInspector
