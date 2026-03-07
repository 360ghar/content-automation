import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Modal, ModalBody, ModalFooter } from '../ui/Modal'
import { Button } from '../ui/Button'
import { Input } from '../ui/Input'
import { Select } from '../ui/Select'
import { Checkbox } from '../ui/Checkbox'
import { useProjectStore } from '../../stores/projectStore'
import { cn } from '../../lib/utils'

interface NewProjectModalProps {
  open: boolean
  onClose: () => void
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
        onClick={() => setIsOpen(!isOpen)}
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

export function NewProjectModal({ open, onClose }: NewProjectModalProps) {
  const navigate = useNavigate()
  const { createProject, isLoading } = useProjectStore()
  const [name, setName] = useState('')
  const [error, setError] = useState('')

  // Video settings
  const [aspectRatio, setAspectRatio] = useState('16:9')
  const [resolution, setResolution] = useState('1080p')
  const [frameRate, setFrameRate] = useState('24')
  const [targetDuration, setTargetDuration] = useState('')

  // Generation scope
  const [targetStage, setTargetStage] = useState('assembly')
  const [skipAudio, setSkipAudio] = useState(false)

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()

    if (!name.trim()) {
      setError('Please enter a project name')
      return
    }

    try {
      const project = await createProject({
        name: name.trim(),
        aspect_ratio: aspectRatio,
        resolution,
        frame_rate: Number(frameRate),
        target_duration: targetDuration ? Number(targetDuration) : null,
        target_stage: targetStage,
        skip_audio: skipAudio,
      })
      onClose()
      navigate(`/project/${project.id}`)
    } catch {
      setError('Failed to create project. Please try again.')
    }
  }

  const handleClose = () => {
    setName('')
    setError('')
    setAspectRatio('16:9')
    setResolution('1080p')
    setFrameRate('24')
    setTargetDuration('')
    setTargetStage('assembly')
    setSkipAudio(false)
    onClose()
  }

  return (
    <Modal
      open={open}
      onClose={handleClose}
      title="New Project"
      description="Configure your video project settings"
      size="lg"
    >
      <form onSubmit={handleSubmit}>
        <ModalBody className="space-y-4">
          {/* Basic: Project Name */}
          <Input
            label="Project Name"
            placeholder="e.g., My Awesome Video"
            value={name}
            onChange={(e) => {
              setName(e.target.value)
              setError('')
            }}
            error={error}
            autoFocus
          />

          {/* Video Settings (collapsed) */}
          <CollapsibleSection title="Video Settings">
            <div className="grid grid-cols-2 gap-4">
              <Select
                label="Aspect Ratio"
                options={ASPECT_RATIO_OPTIONS}
                value={aspectRatio}
                onChange={(e) => setAspectRatio(e.target.value)}
              />
              <Select
                label="Resolution"
                options={RESOLUTION_OPTIONS}
                value={resolution}
                onChange={(e) => setResolution(e.target.value)}
              />
            </div>
            <div className="grid grid-cols-2 gap-4">
              <Select
                label="Frame Rate"
                options={FRAME_RATE_OPTIONS}
                value={frameRate}
                onChange={(e) => setFrameRate(e.target.value)}
              />
              <Input
                label="Target Duration (seconds)"
                type="number"
                placeholder="e.g., 60"
                value={targetDuration}
                onChange={(e) => setTargetDuration(e.target.value)}
                min={1}
                max={3600}
                hint="Optional. Leave empty for auto."
              />
            </div>
          </CollapsibleSection>

          {/* Generation Scope (collapsed) */}
          <CollapsibleSection title="Generation Scope">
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
                      targetStage === option.value
                        ? 'border-primary-300 dark:border-primary-700 bg-primary-50/50 dark:bg-primary-900/10'
                        : 'border-transparent hover:bg-surface-50 dark:hover:bg-surface-800/50'
                    )}
                  >
                    <input
                      type="radio"
                      name="targetStage"
                      value={option.value}
                      checked={targetStage === option.value}
                      onChange={(e) => setTargetStage(e.target.value)}
                      className="h-4 w-4 text-primary-600 border-surface-300 focus:ring-primary-500 dark:border-surface-600 dark:bg-surface-800"
                    />
                    <span
                      className={cn(
                        'text-sm',
                        targetStage === option.value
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

            <div className="pt-2 border-t border-surface-200 dark:border-surface-700">
              <Checkbox
                label="Skip audio generation"
                checked={skipAudio}
                onChange={setSkipAudio}
              />
              <p className="text-xs text-surface-500 dark:text-surface-400 mt-1 ml-7">
                Skip voiceover, music, and sound effects
              </p>
            </div>
          </CollapsibleSection>

          <p className="text-sm text-surface-500 dark:text-surface-400">
            You'll be able to describe your video idea after creating the project.
          </p>
        </ModalBody>
        <ModalFooter>
          <Button type="button" variant="ghost" onClick={handleClose}>
            Cancel
          </Button>
          <Button type="submit" variant="primary" loading={isLoading}>
            Create Project
          </Button>
        </ModalFooter>
      </form>
    </Modal>
  )
}
