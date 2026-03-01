import React, { useState } from 'react'
import * as DialogPrimitive from '@radix-ui/react-dialog'
import { cn } from '../../lib/utils'
import { Button } from '../ui/Button'
import { Badge } from '../ui/Badge'
import { Textarea } from '../ui/Textarea'
import { Input } from '../ui/Input'
import {
  X,
  ChevronDown,
  ChevronUp,
  Check,
  MessageSquare,
  Edit3,
  Film,
  Clock,
  Eye,
  Play,
} from 'lucide-react'

interface Shot {
  id: string
  number: number
  description: string
  duration: string
  cameraAngle?: string
  dialogue?: string
  notes?: string
}

interface Scene {
  id: string
  number: number
  title: string
  location: string
  timeOfDay: string
  shots: Shot[]
}

interface Act {
  id: string
  number: number
  title: string
  description: string
  scenes: Scene[]
}

interface Script {
  title: string
  logline: string
  acts: Act[]
}

interface ScriptReviewModalProps {
  open: boolean
  onClose: () => void
  script: Script
  onApprove: (script: Script) => void
  onRequestChanges: (feedback: string) => void
  onUpdate?: (script: Script) => void
}

const ScriptReviewModal: React.FC<ScriptReviewModalProps> = ({
  open,
  onClose,
  script,
  onApprove,
  onRequestChanges,
  onUpdate,
}) => {
  const [expandedActs, setExpandedActs] = useState<Set<string>>(new Set(script.acts.map((a) => a.id)))
  const [expandedScenes, setExpandedScenes] = useState<Set<string>>(new Set())
  const [editingShot, setEditingShot] = useState<string | null>(null)
  const [editedScript, setEditedScript] = useState<Script>(script)
  const [changeRequest, setChangeRequest] = useState('')
  const [showChangeRequest, setShowChangeRequest] = useState(false)

  const toggleAct = (actId: string) => {
    setExpandedActs((prev) => {
      const next = new Set(prev)
      if (next.has(actId)) {
        next.delete(actId)
      } else {
        next.add(actId)
      }
      return next
    })
  }

  const toggleScene = (sceneId: string) => {
    setExpandedScenes((prev) => {
      const next = new Set(prev)
      if (next.has(sceneId)) {
        next.delete(sceneId)
      } else {
        next.add(sceneId)
      }
      return next
    })
  }

  const updateShot = (actId: string, sceneId: string, shotId: string, field: keyof Shot, value: string) => {
    setEditedScript((prev) => ({
      ...prev,
      acts: prev.acts.map((act) =>
        act.id === actId
          ? {
              ...act,
              scenes: act.scenes.map((scene) =>
                scene.id === sceneId
                  ? {
                      ...scene,
                      shots: scene.shots.map((shot) =>
                        shot.id === shotId ? { ...shot, [field]: value } : shot
                      ),
                    }
                  : scene
              ),
            }
          : act
      ),
    }))
  }

  const saveShotEdit = () => {
    onUpdate?.(editedScript)
    setEditingShot(null)
  }

  const getTotalDuration = () => {
    let totalMinutes = 0
    script.acts.forEach((act) => {
      act.scenes.forEach((scene) => {
        scene.shots.forEach((shot) => {
          const match = shot.duration.match(/(\d+):(\d+)/)
          if (match) {
            totalMinutes += parseInt(match[1]) * 60 + parseInt(match[2])
          } else {
            const seconds = parseInt(shot.duration)
            if (!isNaN(seconds)) {
              totalMinutes += seconds
            }
          }
        })
      })
    })
    const minutes = Math.floor(totalMinutes / 60)
    const seconds = totalMinutes % 60
    return `${minutes}:${seconds.toString().padStart(2, '0')}`
  }

  const getTotalShots = () => {
    return script.acts.reduce((total, act) => 
      total + act.scenes.reduce((sceneTotal, scene) => 
        sceneTotal + scene.shots.length, 0), 0)
  }

  return (
    <DialogPrimitive.Root open={open} onOpenChange={(isOpen) => !isOpen && onClose()}>
      <DialogPrimitive.Portal>
        <DialogPrimitive.Overlay
          className={cn(
            'fixed inset-0 z-50 bg-black/60 backdrop-blur-sm',
            'data-[state=open]:animate-fade-in data-[state=closed]:animate-fade-out'
          )}
        />
        <DialogPrimitive.Content
          className={cn(
            'fixed inset-4 md:inset-8 z-50 overflow-hidden',
            'bg-white dark:bg-surface-900 rounded-2xl shadow-2xl',
            'border border-surface-200 dark:border-surface-800',
            'flex flex-col',
            'data-[state=open]:animate-scale-in data-[state=closed]:animate-scale-out'
          )}
        >
          <div className="flex items-center justify-between px-6 py-4 border-b border-surface-200 dark:border-surface-800">
            <div className="flex items-center gap-3">
              <div className="p-2 rounded-xl bg-primary-100 dark:bg-primary-900/30">
                <Film className="h-5 w-5 text-primary-600 dark:text-primary-400" />
              </div>
              <div>
                <DialogPrimitive.Title className="text-xl font-semibold text-surface-900 dark:text-surface-100">
                  Script Review
                </DialogPrimitive.Title>
                <DialogPrimitive.Description className="text-sm text-surface-500 dark:text-surface-400">
                  Review the script structure before asset generation
                </DialogPrimitive.Description>
              </div>
            </div>
            <div className="flex items-center gap-4">
              <div className="flex items-center gap-4 text-sm text-surface-500">
                <span className="flex items-center gap-1">
                  <Play className="h-4 w-4" />
                  {getTotalDuration()} total
                </span>
                <span className="flex items-center gap-1">
                  <Eye className="h-4 w-4" />
                  {getTotalShots()} shots
                </span>
              </div>
              <Badge variant="warning" dot>
                Pending Review
              </Badge>
              <DialogPrimitive.Close asChild>
                <button
                  className={cn(
                    'rounded-lg p-2 text-surface-400 hover:text-surface-600',
                    'hover:bg-surface-100 dark:hover:bg-surface-800',
                    'transition-colors duration-200'
                  )}
                  aria-label="Close"
                >
                  <X className="h-5 w-5" />
                </button>
              </DialogPrimitive.Close>
            </div>
          </div>

          <div className="flex-1 overflow-y-auto px-6 py-4">
            <div className="max-w-4xl mx-auto">
              <div className="mb-6 p-4 bg-surface-50 dark:bg-surface-800 rounded-xl">
                <h2 className="text-xl font-semibold text-surface-900 dark:text-surface-100 mb-2">
                  {script.title}
                </h2>
                <p className="text-surface-600 dark:text-surface-400 italic">"{script.logline}"</p>
              </div>

              <div className="space-y-4">
                {script.acts.map((act) => (
                  <div
                    key={act.id}
                    className="border border-surface-200 dark:border-surface-700 rounded-xl overflow-hidden"
                  >
                    <button
                      onClick={() => toggleAct(act.id)}
                      className="w-full flex items-center justify-between px-4 py-3 bg-surface-100 dark:bg-surface-800 hover:bg-surface-200 dark:hover:bg-surface-700 transition-colors"
                    >
                      <div className="flex items-center gap-3">
                        <Badge variant="info" size="sm">
                          Act {act.number}
                        </Badge>
                        <span className="font-medium text-surface-900 dark:text-surface-100">
                          {act.title}
                        </span>
                        <span className="text-sm text-surface-500">
                          {act.scenes.length} scenes
                        </span>
                      </div>
                      {expandedActs.has(act.id) ? (
                        <ChevronUp className="h-5 w-5 text-surface-400" />
                      ) : (
                        <ChevronDown className="h-5 w-5 text-surface-400" />
                      )}
                    </button>

                    {expandedActs.has(act.id) && (
                      <div className="bg-white dark:bg-surface-900">
                        {act.description && (
                          <p className="px-4 py-2 text-sm text-surface-600 dark:text-surface-400 border-b border-surface-100 dark:border-surface-800">
                            {act.description}
                          </p>
                        )}
                        <div className="divide-y divide-surface-100 dark:divide-surface-800">
                          {act.scenes.map((scene) => (
                            <div key={scene.id} className="border-l-4 border-primary-500">
                              <button
                                onClick={() => toggleScene(scene.id)}
                                className="w-full flex items-center justify-between px-4 py-3 hover:bg-surface-50 dark:hover:bg-surface-800/50 transition-colors"
                              >
                                <div className="flex items-center gap-3">
                                  <Badge variant="default" size="sm">
                                    Scene {scene.number}
                                  </Badge>
                                  <span className="font-medium text-surface-800 dark:text-surface-200">
                                    {scene.title}
                                  </span>
                                  <span className="text-xs text-surface-500">
                                    {scene.location} • {scene.timeOfDay}
                                  </span>
                                </div>
                                <div className="flex items-center gap-2">
                                  <Badge variant="default" size="sm">
                                    {scene.shots.length} shots
                                  </Badge>
                                  {expandedScenes.has(scene.id) ? (
                                    <ChevronUp className="h-4 w-4 text-surface-400" />
                                  ) : (
                                    <ChevronDown className="h-4 w-4 text-surface-400" />
                                  )}
                                </div>
                              </button>

                              {expandedScenes.has(scene.id) && (
                                <div className="px-4 pb-3 space-y-2">
                                  {scene.shots.map((shot) => (
                                    <div
                                      key={shot.id}
                                      className={cn(
                                        'p-3 rounded-lg border transition-colors',
                                        editingShot === shot.id
                                          ? 'border-primary-500 bg-primary-50/50 dark:bg-primary-900/10'
                                          : 'border-surface-200 dark:border-surface-700'
                                      )}
                                    >
                                      <div className="flex items-start justify-between">
                                        <div className="flex items-center gap-2 mb-2">
                                          <span className="text-xs font-medium text-primary-600 dark:text-primary-400">
                                            Shot {shot.number}
                                          </span>
                                          <span className="flex items-center gap-1 text-xs text-surface-500">
                                            <Clock className="h-3 w-3" />
                                            {shot.duration}
                                          </span>
                                          {shot.cameraAngle && (
                                            <Badge variant="default" size="sm">
                                              {shot.cameraAngle}
                                            </Badge>
                                          )}
                                        </div>
                                        <Button
                                          variant="ghost"
                                          size="sm"
                                          onClick={() =>
                                            editingShot === shot.id
                                              ? saveShotEdit()
                                              : setEditingShot(shot.id)
                                          }
                                          leftIcon={
                                            editingShot === shot.id ? (
                                              <Check className="h-3 w-3" />
                                            ) : (
                                              <Edit3 className="h-3 w-3" />
                                            )
                                          }
                                        >
                                          {editingShot === shot.id ? 'Save' : 'Edit'}
                                        </Button>
                                      </div>
                                      {editingShot === shot.id ? (
                                        <div className="space-y-3">
                                          <Textarea
                                            value={shot.description}
                                            onChange={(e) =>
                                              updateShot(
                                                act.id,
                                                scene.id,
                                                shot.id,
                                                'description',
                                                e.target.value
                                              )
                                            }
                                            autoGrow
                                            minRows={2}
                                          />
                                          <Input
                                            value={shot.dialogue || ''}
                                            onChange={(e) =>
                                              updateShot(
                                                act.id,
                                                scene.id,
                                                shot.id,
                                                'dialogue',
                                                e.target.value
                                              )
                                            }
                                            placeholder="Dialogue (optional)"
                                            inputSize="sm"
                                          />
                                        </div>
                                      ) : (
                                        <>
                                          <p className="text-sm text-surface-700 dark:text-surface-300">
                                            {shot.description}
                                          </p>
                                          {shot.dialogue && (
                                            <p className="mt-2 text-sm text-surface-500 italic">
                                              "{shot.dialogue}"
                                            </p>
                                          )}
                                        </>
                                      )}
                                    </div>
                                  ))}
                                </div>
                              )}
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>
          </div>

          <div className="px-6 py-4 border-t border-surface-200 dark:border-surface-800 bg-surface-50 dark:bg-surface-800/50">
            {showChangeRequest ? (
              <div className="space-y-3">
                <Textarea
                  label="Request Changes"
                  placeholder="Describe what changes you'd like to see..."
                  value={changeRequest}
                  onChange={(e) => setChangeRequest(e.target.value)}
                  autoGrow
                  minRows={2}
                />
                <div className="flex justify-end gap-2">
                  <Button variant="ghost" onClick={() => setShowChangeRequest(false)}>
                    Cancel
                  </Button>
                  <Button
                    variant="outline"
                    onClick={() => {
                      onRequestChanges(changeRequest)
                      setShowChangeRequest(false)
                      setChangeRequest('')
                    }}
                    leftIcon={<MessageSquare className="h-4 w-4" />}
                    disabled={!changeRequest.trim()}
                  >
                    Submit Request
                  </Button>
                </div>
              </div>
            ) : (
              <div className="flex items-center justify-between">
                <Button
                  variant="outline"
                  onClick={() => setShowChangeRequest(true)}
                  leftIcon={<MessageSquare className="h-4 w-4" />}
                >
                  Request Changes
                </Button>
                <Button
                  variant="primary"
                  size="lg"
                  onClick={() => onApprove(script)}
                  leftIcon={<Check className="h-4 w-4" />}
                >
                  Approve Script
                </Button>
              </div>
            )}
          </div>
        </DialogPrimitive.Content>
      </DialogPrimitive.Portal>
    </DialogPrimitive.Root>
  )
}

export { ScriptReviewModal }
export type { ScriptReviewModalProps, Script, Act, Scene, Shot }