import { useEffect, useMemo, useRef, useState } from 'react'
import type { ProjectConfig } from '@madnis-media/shared'

import { projectService } from '@/services/projectService'
import type { CreateProjectInput } from '@/types'
import { cn } from '@/lib/utils'
import { Button } from '../ui/Button'
import { Checkbox } from '../ui/Checkbox'
import { Input } from '../ui/Input'
import { Select } from '../ui/Select'
import {
  applyProjectSetupDefaults,
  createProjectSetupDraft,
  type ProjectSetupDraft,
  type ProjectSetupField,
} from './projectSetupFormState'

export interface ProjectSetupValues extends CreateProjectInput {}

interface ProjectSetupFormProps {
  initialName?: string
  initialDescription?: string
  submitLabel?: string
  submitting?: boolean
  autoFocusName?: boolean
  onCancel?: () => void
  onSubmit: (values: ProjectSetupValues) => Promise<void> | void
}

const ASPECT_RATIO_OPTIONS = [
  { value: '16:9', label: '16:9 (Landscape)' },
  { value: '9:16', label: '9:16 (Portrait)' },
  { value: '1:1', label: '1:1 (Square)' },
  { value: '4:3', label: '4:3 (Classic)' },
]

const RESOLUTION_OPTIONS = [
  { value: '720p', label: '720p' },
  { value: '1080p', label: '1080p (Recommended)' },
  { value: '4k', label: '4K' },
]

const FRAME_RATE_OPTIONS = [
  { value: '24', label: '24 fps (Cinematic)' },
  { value: '30', label: '30 fps' },
  { value: '60', label: '60 fps (Smooth)' },
]

const TARGET_STAGE_OPTIONS = [
  { value: 'scripts', label: 'Scripts only' },
  { value: 'prompts', label: 'Scripts + Prompts' },
  { value: 'images', label: 'Scripts + Prompts + Images' },
  { value: 'videos', label: 'Scripts + Prompts + Images + Videos' },
  { value: 'audio', label: 'Scripts + Prompts + Images + Videos + Audio' },
  { value: 'assembly', label: 'Everything (Full Video)' },
]

const FALLBACK_CONFIG: ProjectConfig = {
  aspect_ratio: '16:9',
  target_resolution: '1080p',
  frame_rate: 24,
  target_stage: 'assembly',
  skip_audio: false,
  qc_required: false,
  require_approval: false,
}

function CollapsibleSection({
  title,
  defaultOpen = false,
  children,
}: {
  title: string
  defaultOpen?: boolean
  children: React.ReactNode
}) {
  const [isOpen, setIsOpen] = useState(defaultOpen)

  return (
    <div className="border border-surface-200 dark:border-surface-700 rounded-xl overflow-hidden">
      <button
        type="button"
        onClick={() => setIsOpen((open) => !open)}
        className={cn(
          'flex items-center justify-between w-full px-4 py-3 text-left',
          'text-sm font-medium text-surface-700 dark:text-surface-200',
          'hover:bg-surface-50 dark:hover:bg-surface-800/50 transition-colors duration-200'
        )}
      >
        <span>{title}</span>
        <svg
          className={cn(
            'w-4 h-4 text-surface-400 transition-transform duration-200',
            isOpen && 'rotate-180'
          )}
          fill="none"
          stroke="currentColor"
          viewBox="0 0 24 24"
        >
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
        </svg>
      </button>
      {isOpen && (
        <div className="px-4 pb-4 pt-1 space-y-4 animate-fade-in border-t border-surface-200 dark:border-surface-700">
          {children}
        </div>
      )}
    </div>
  )
}

export function ProjectSetupForm({
  initialName = '',
  initialDescription,
  submitLabel = 'Create Project',
  submitting = false,
  autoFocusName = false,
  onCancel,
  onSubmit,
}: ProjectSetupFormProps) {
  const [name, setName] = useState(initialName)
  const [description, setDescription] = useState(initialDescription || '')
  const [draft, setDraft] = useState<ProjectSetupDraft>(() => createProjectSetupDraft(FALLBACK_CONFIG))
  const dirtyFieldsRef = useRef<Set<ProjectSetupField>>(new Set())
  const [error, setError] = useState('')

  const updateDraftField = <K extends ProjectSetupField>(field: K, value: ProjectSetupDraft[K]) => {
    setDraft((current) => ({
      ...current,
      [field]: value,
    }))

    if (!dirtyFieldsRef.current.has(field)) {
      dirtyFieldsRef.current = new Set(dirtyFieldsRef.current).add(field)
    }
  }

  useEffect(() => {
    let isActive = true

    const loadDefaults = async () => {
      try {
        const config = await projectService.getDefaultConfig()
        if (!isActive) {
          return
        }
        setDraft((current) =>
          applyProjectSetupDefaults(current, config, dirtyFieldsRef.current)
        )
      } catch {
        // Defaults already set from FALLBACK_CONFIG in useState initializer
      }
    }

    void loadDefaults()
    return () => {
      isActive = false
    }
  }, [])

  useEffect(() => {
    setName(initialName)
  }, [initialName])

  useEffect(() => {
    setDescription(initialDescription || '')
  }, [initialDescription])

  const durationHint = useMemo(
    () => `Aspect ${draft.aspectRatio}, ${draft.resolution}, ${draft.frameRate} fps`,
    [draft.aspectRatio, draft.resolution, draft.frameRate]
  )

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault()
    if (!name.trim()) {
      setError('Please enter a project name')
      return
    }

    setError('')
    await onSubmit({
      name: name.trim(),
      description: description.trim() || undefined,
      aspect_ratio: draft.aspectRatio,
      resolution: draft.resolution,
      frame_rate: Number(draft.frameRate),
      target_duration: draft.targetDuration != null && draft.targetDuration !== '' ? Number(draft.targetDuration) : null,
      target_stage: draft.targetStage,
      skip_audio: draft.skipAudio,
      qc_required: draft.qcRequired,
      require_approval: draft.requireApproval,
    })
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <Input
        label="Project Name"
        placeholder="e.g., My Awesome Video"
        value={name}
        onChange={(e) => {
          setName(e.target.value)
          setError('')
        }}
        error={error}
        autoFocus={autoFocusName}
      />

      <Input
        label="Seed Prompt"
        placeholder="Optional. Used for templates or starting context."
        value={description}
        onChange={(e) => setDescription(e.target.value)}
      />

      <CollapsibleSection title="Video Settings" defaultOpen>
        <div className="grid grid-cols-2 gap-4">
          <Select
            label="Aspect Ratio"
            options={ASPECT_RATIO_OPTIONS}
            value={draft.aspectRatio}
            onChange={(e) => updateDraftField('aspectRatio', e.target.value)}
          />
          <Select
            label="Resolution"
            options={RESOLUTION_OPTIONS}
            value={draft.resolution}
            onChange={(e) => updateDraftField('resolution', e.target.value)}
          />
        </div>
        <div className="grid grid-cols-2 gap-4">
          <Select
            label="Frame Rate"
            options={FRAME_RATE_OPTIONS}
            value={draft.frameRate}
            onChange={(e) => updateDraftField('frameRate', e.target.value)}
          />
          <Input
            label="Target Duration (seconds)"
            type="number"
            placeholder="e.g., 60"
            value={draft.targetDuration}
            onChange={(e) => updateDraftField('targetDuration', e.target.value)}
            min={1}
            max={3600}
            hint={durationHint}
          />
        </div>
      </CollapsibleSection>

      <CollapsibleSection title="Pipeline Behavior" defaultOpen>
        <div className="space-y-2">
          <label className="block text-sm font-medium text-surface-700 dark:text-surface-200 mb-2">
            What to generate
          </label>
          <div className="space-y-1.5">
            {TARGET_STAGE_OPTIONS.map((option) => (
              <label
                key={option.value}
                className={cn(
                  'flex items-center gap-3 px-3 py-2.5 rounded-xl cursor-pointer transition-all duration-200',
                  'border',
                  draft.targetStage === option.value
                    ? 'border-primary-300 dark:border-primary-700 bg-primary-50/50 dark:bg-primary-900/10'
                    : 'border-transparent hover:bg-surface-50 dark:hover:bg-surface-800/50'
                )}
              >
                <input
                  type="radio"
                  name="targetStage"
                  value={option.value}
                  checked={draft.targetStage === option.value}
                  onChange={(e) => updateDraftField('targetStage', e.target.value)}
                  className="h-4 w-4 text-primary-600 border-surface-300 focus:ring-primary-500 dark:border-surface-600 dark:bg-surface-800"
                />
                <span
                  className={cn(
                    'text-sm',
                    draft.targetStage === option.value
                      ? 'font-medium text-surface-900 dark:text-surface-100'
                      : 'text-surface-600 dark:text-surface-400'
                  )}
                >
                  {option.label}
                </span>
              </label>
            ))}
          </div>
        </div>

        <div className="pt-2 border-t border-surface-200 dark:border-surface-700 space-y-3">
          <Checkbox
            label="Skip audio generation"
            checked={draft.skipAudio}
            onChange={(checked) => updateDraftField('skipAudio', checked)}
          />
          <Checkbox
            label="QC required"
            checked={draft.qcRequired}
            onChange={(checked) => updateDraftField('qcRequired', checked)}
          />
          <Checkbox
            label="Approval required"
            checked={draft.requireApproval}
            onChange={(checked) => updateDraftField('requireApproval', checked)}
          />
        </div>
      </CollapsibleSection>

      <div className="flex justify-end gap-2">
        {onCancel ? (
          <Button type="button" variant="ghost" onClick={onCancel}>
            Cancel
          </Button>
        ) : null}
        <Button type="submit" loading={submitting}>
          {submitLabel}
        </Button>
      </div>
    </form>
  )
}
