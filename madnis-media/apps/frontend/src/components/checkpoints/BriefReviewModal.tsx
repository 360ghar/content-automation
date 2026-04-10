import React, { useState } from 'react'
import * as DialogPrimitive from '@radix-ui/react-dialog'
import { cn } from '../../lib/utils'
import { Button } from '../ui/Button'
import { Input } from '../ui/Input'
import { Textarea } from '../ui/Textarea'
import { Badge } from '../ui/Badge'
import {
  X,
  ChevronDown,
  ChevronUp,
  Edit3,
  Check,
  RefreshCcw,
  Clapperboard,
  Users,
  MapPin,
  Palette,
  Clock,
  Film,
  Globe,
  Plus,
  Trash2,
} from 'lucide-react'

interface Character {
  id: string
  name: string
  description: string
  role: string
}

interface TechnicalSpecs {
  aspectRatio: string
  frameRate: string
  language: string
  resolution?: string
}

interface CreativeBrief {
  title: string
  logline: string
  mainCharacters: Character[]
  setting: string
  visualStyle: string
  duration: string
  technicalSpecs: TechnicalSpecs
}

interface BriefReviewModalProps {
  open: boolean
  onClose: () => void
  brief: CreativeBrief
  onApprove: (brief: CreativeBrief) => void
  onStartOver: () => void
  onUpdate?: (brief: CreativeBrief) => void
}

const BriefReviewModal: React.FC<BriefReviewModalProps> = ({
  open,
  onClose,
  brief,
  onApprove,
  onStartOver,
  onUpdate,
}) => {
  const [isEditing, setIsEditing] = useState(false)
  const [editedBrief, setEditedBrief] = useState<CreativeBrief>(brief)
  const [expandedCharacters, setExpandedCharacters] = useState<Set<string>>(new Set())

  const handleSave = () => {
    onUpdate?.(editedBrief)
    setIsEditing(false)
  }

  const handleCancel = () => {
    setEditedBrief(brief)
    setIsEditing(false)
  }

  const toggleCharacter = (id: string) => {
    setExpandedCharacters((prev) => {
      const next = new Set(prev)
      if (next.has(id)) {
        next.delete(id)
      } else {
        next.add(id)
      }
      return next
    })
  }

  const addCharacter = () => {
    const newCharacter: Character = {
      id: `char-${Date.now()}`,
      name: 'New Character',
      description: '',
      role: 'Supporting',
    }
    setEditedBrief((prev) => ({
      ...prev,
      mainCharacters: [...prev.mainCharacters, newCharacter],
    }))
  }

  const removeCharacter = (id: string) => {
    setEditedBrief((prev) => ({
      ...prev,
      mainCharacters: prev.mainCharacters.filter((c) => c.id !== id),
    }))
  }

  const updateCharacter = (id: string, field: keyof Character, value: string) => {
    setEditedBrief((prev) => ({
      ...prev,
      mainCharacters: prev.mainCharacters.map((c) =>
        c.id === id ? { ...c, [field]: value } : c
      ),
    }))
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
                <Clapperboard className="h-5 w-5 text-primary-600 dark:text-primary-400" />
              </div>
              <div>
                <DialogPrimitive.Title className="text-xl font-semibold text-surface-900 dark:text-surface-100">
                  {isEditing ? 'Edit Creative Brief' : 'Review Creative Brief'}
                </DialogPrimitive.Title>
                <DialogPrimitive.Description className="text-sm text-surface-500 dark:text-surface-400">
                  {isEditing
                    ? 'Make changes to your video concept'
                    : 'Review and approve your video concept before generation'}
                </DialogPrimitive.Description>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <Badge variant={isEditing ? 'warning' : 'info'} dot>
                {isEditing ? 'Editing' : 'Pending Review'}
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
            <div className="max-w-3xl mx-auto space-y-6">
              <Section
                icon={Clapperboard}
                title="Title"
                isEditing={isEditing}
              >
                {isEditing ? (
                  <Input
                    value={editedBrief.title}
                    onChange={(e) =>
                      setEditedBrief((prev) => ({ ...prev, title: e.target.value }))
                    }
                    placeholder="Enter video title"
                  />
                ) : (
                  <p className="text-lg font-medium text-surface-900 dark:text-surface-100">
                    {brief.title}
                  </p>
                )}
              </Section>

              <Section
                icon={Film}
                title="Logline"
                isEditing={isEditing}
              >
                {isEditing ? (
                  <Textarea
                    value={editedBrief.logline}
                    onChange={(e) =>
                      setEditedBrief((prev) => ({ ...prev, logline: e.target.value }))
                    }
                    placeholder="Enter a compelling logline"
                    autoGrow
                    minRows={2}
                    maxRows={4}
                  />
                ) : (
                  <p className="text-surface-700 dark:text-surface-300 italic">
                    "{brief.logline}"
                  </p>
                )}
              </Section>

              <div className="border border-surface-200 dark:border-surface-700 rounded-xl overflow-hidden">
                <div className="flex items-center justify-between px-4 py-3 bg-surface-50 dark:bg-surface-800">
                  <div className="flex items-center gap-2">
                    <Users className="h-4 w-4 text-surface-500" />
                    <span className="text-sm font-medium text-surface-700 dark:text-surface-200">
                      Main Characters
                    </span>
                    <Badge variant="default" size="sm">
                      {isEditing ? editedBrief.mainCharacters.length : brief.mainCharacters.length}
                    </Badge>
                  </div>
                  {isEditing && (
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={addCharacter}
                      leftIcon={<Plus className="h-4 w-4" />}
                    >
                      Add
                    </Button>
                  )}
                </div>
                <div className="divide-y divide-surface-200 dark:divide-surface-700">
                  {(isEditing ? editedBrief.mainCharacters : brief.mainCharacters).map(
                    (character) => (
                      <div key={character.id} className="bg-white dark:bg-surface-900">
                        <button
                          onClick={() => !isEditing && toggleCharacter(character.id)}
                          className="w-full flex items-center justify-between px-4 py-3 hover:bg-surface-50 dark:hover:bg-surface-800 transition-colors"
                        >
                          <div className="flex items-center gap-3">
                            {isEditing ? (
                              <Input
                                value={character.name}
                                onChange={(e) =>
                                  updateCharacter(character.id, 'name', e.target.value)
                                }
                                className="w-48"
                                inputSize="sm"
                              />
                            ) : (
                              <span className="font-medium text-surface-900 dark:text-surface-100">
                                {character.name}
                              </span>
                            )}
                            <Badge
                              variant={
                                character.role === 'Lead'
                                  ? 'info'
                                  : character.role === 'Supporting'
                                  ? 'default'
                                  : 'warning'
                              }
                              size="sm"
                            >
                              {character.role}
                            </Badge>
                          </div>
                          <div className="flex items-center gap-2">
                            {isEditing && (
                              <Button
                                variant="ghost"
                                size="sm"
                                onClick={(e) => {
                                  e.stopPropagation()
                                  removeCharacter(character.id)
                                }}
                                className="text-error-500 hover:text-error-600"
                              >
                                <Trash2 className="h-4 w-4" />
                              </Button>
                            )}
                            {!isEditing && (
                              expandedCharacters.has(character.id) ? (
                                <ChevronUp className="h-4 w-4 text-surface-400" />
                              ) : (
                                <ChevronDown className="h-4 w-4 text-surface-400" />
                              )
                            )}
                          </div>
                        </button>
                        {(isEditing || expandedCharacters.has(character.id)) && (
                          <div className="px-4 pb-3">
                            {isEditing ? (
                              <div className="space-y-3">
                                <div>
                                  <label className="text-xs text-surface-500 mb-1 block">Role</label>
                                  <select
                                    value={character.role}
                                    onChange={(e) =>
                                      updateCharacter(character.id, 'role', e.target.value)
                                    }
                                    className="w-full rounded-lg border border-surface-300 dark:border-surface-600 bg-white dark:bg-surface-800 px-3 py-2 text-sm"
                                  >
                                    <option value="Lead">Lead</option>
                                    <option value="Supporting">Supporting</option>
                                    <option value="Background">Background</option>
                                  </select>
                                </div>
                                <Textarea
                                  value={character.description}
                                  onChange={(e) =>
                                    updateCharacter(character.id, 'description', e.target.value)
                                  }
                                  placeholder="Character description"
                                  autoGrow
                                  minRows={2}
                                />
                              </div>
                            ) : (
                              <p className="text-sm text-surface-600 dark:text-surface-400">
                                {character.description}
                              </p>
                            )}
                          </div>
                        )}
                      </div>
                    )
                  )}
                </div>
              </div>

              <Section
                icon={MapPin}
                title="Setting"
                isEditing={isEditing}
              >
                {isEditing ? (
                  <Textarea
                    value={editedBrief.setting}
                    onChange={(e) =>
                      setEditedBrief((prev) => ({ ...prev, setting: e.target.value }))
                    }
                    placeholder="Describe the setting"
                    autoGrow
                    minRows={2}
                  />
                ) : (
                  <p className="text-surface-700 dark:text-surface-300">{brief.setting}</p>
                )}
              </Section>

              <Section
                icon={Palette}
                title="Visual Style"
                isEditing={isEditing}
              >
                {isEditing ? (
                  <Textarea
                    value={editedBrief.visualStyle}
                    onChange={(e) =>
                      setEditedBrief((prev) => ({ ...prev, visualStyle: e.target.value }))
                    }
                    placeholder="Describe the visual style"
                    autoGrow
                    minRows={2}
                  />
                ) : (
                  <p className="text-surface-700 dark:text-surface-300">{brief.visualStyle}</p>
                )}
              </Section>

              <Section
                icon={Clock}
                title="Duration"
                isEditing={isEditing}
              >
                {isEditing ? (
                  <Input
                    value={editedBrief.duration}
                    onChange={(e) =>
                      setEditedBrief((prev) => ({ ...prev, duration: e.target.value }))
                    }
                    placeholder="e.g., 2-3 minutes"
                  />
                ) : (
                  <p className="text-surface-700 dark:text-surface-300">{brief.duration}</p>
                )}
              </Section>

              <Section
                icon={Globe}
                title="Technical Specs"
                isEditing={isEditing}
              >
                {isEditing ? (
                  <div className="grid grid-cols-2 gap-4">
                    <div>
                      <label className="text-xs text-surface-500 mb-1 block">Aspect Ratio</label>
                      <select
                        value={editedBrief.technicalSpecs.aspectRatio}
                        onChange={(e) =>
                          setEditedBrief((prev) => ({
                            ...prev,
                            technicalSpecs: {
                              ...prev.technicalSpecs,
                              aspectRatio: e.target.value,
                            },
                          }))
                        }
                        className="w-full rounded-lg border border-surface-300 dark:border-surface-600 bg-white dark:bg-surface-800 px-3 py-2 text-sm"
                      >
                        <option value="16:9">16:9 (Widescreen)</option>
                        <option value="9:16">9:16 (Portrait)</option>
                        <option value="1:1">1:1 (Square)</option>
                        <option value="4:3">4:3 (Standard)</option>
                        <option value="2.39:1">2.39:1 (Cinematic)</option>
                      </select>
                    </div>
                    <div>
                      <label className="text-xs text-surface-500 mb-1 block">Frame Rate</label>
                      <select
                        value={editedBrief.technicalSpecs.frameRate}
                        onChange={(e) =>
                          setEditedBrief((prev) => ({
                            ...prev,
                            technicalSpecs: {
                              ...prev.technicalSpecs,
                              frameRate: e.target.value,
                            },
                          }))
                        }
                        className="w-full rounded-lg border border-surface-300 dark:border-surface-600 bg-white dark:bg-surface-800 px-3 py-2 text-sm"
                      >
                        <option value="24fps">24 fps (Cinematic)</option>
                        <option value="30fps">30 fps (Standard)</option>
                        <option value="60fps">60 fps (Smooth)</option>
                      </select>
                    </div>
                    <div className="col-span-2">
                      <label className="text-xs text-surface-500 mb-1 block">Language</label>
                      <Input
                        value={editedBrief.technicalSpecs.language}
                        onChange={(e) =>
                          setEditedBrief((prev) => ({
                            ...prev,
                            technicalSpecs: {
                              ...prev.technicalSpecs,
                              language: e.target.value,
                            },
                          }))
                        }
                        placeholder="e.g., English"
                      />
                    </div>
                  </div>
                ) : (
                  <div className="flex flex-wrap gap-3">
                    <Badge variant="default">{brief.technicalSpecs.aspectRatio}</Badge>
                    <Badge variant="default">{brief.technicalSpecs.frameRate}</Badge>
                    <Badge variant="default">{brief.technicalSpecs.language}</Badge>
                    {brief.technicalSpecs.resolution && (
                      <Badge variant="default">{brief.technicalSpecs.resolution}</Badge>
                    )}
                  </div>
                )}
              </Section>
            </div>
          </div>

          <div className="px-6 py-4 border-t border-surface-200 dark:border-surface-800 bg-surface-50 dark:bg-surface-800/50">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                {!isEditing && (
                  <>
                    <Button
                      variant="destructive"
                      size="lg"
                      onClick={onStartOver}
                      leftIcon={<RefreshCcw className="h-4 w-4" />}
                    >
                      Start Over
                    </Button>
                    <Button
                      variant="outline"
                      size="lg"
                      onClick={() => setIsEditing(true)}
                      leftIcon={<Edit3 className="h-4 w-4" />}
                    >
                      Edit
                    </Button>
                  </>
                )}
                {isEditing && (
                  <Button variant="outline" size="lg" onClick={handleCancel}>
                    Cancel
                  </Button>
                )}
              </div>
              <div className="flex items-center gap-2">
                {isEditing ? (
                  <Button
                    variant="primary"
                    size="lg"
                    onClick={handleSave}
                    leftIcon={<Check className="h-4 w-4" />}
                  >
                    Save Changes
                  </Button>
                ) : (
                  <Button
                    variant="primary"
                    size="lg"
                    onClick={() => onApprove(editedBrief)}
                    leftIcon={<Check className="h-4 w-4" />}
                  >
                    Approve & Continue
                  </Button>
                )}
              </div>
            </div>
          </div>
        </DialogPrimitive.Content>
      </DialogPrimitive.Portal>
    </DialogPrimitive.Root>
  )
}

interface SectionProps {
  icon: React.ComponentType<{ className?: string }>
  title: string
  children: React.ReactNode
  isEditing?: boolean
}

const Section: React.FC<SectionProps> = ({ icon: Icon, title, children, isEditing }) => (
  <div className="space-y-2">
    <div className="flex items-center gap-2">
      <Icon className="h-4 w-4 text-surface-500" />
      <span className="text-sm font-medium text-surface-700 dark:text-surface-200">{title}</span>
    </div>
    <div className={cn('pl-6', isEditing && 'pl-6')}>{children}</div>
  </div>
)

export { BriefReviewModal }
export type { BriefReviewModalProps, CreativeBrief, Character, TechnicalSpecs }