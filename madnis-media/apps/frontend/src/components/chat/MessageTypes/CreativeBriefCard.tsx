import React, { useState } from 'react'
import { cn } from '../../../lib/utils'
import { Card, CardHeader, CardBody, CardFooter } from '../../ui/Card'
import { Button } from '../../ui/Button'
import { Badge } from '../../ui/Badge'
import { ChevronDown, ChevronUp, Edit3, Check, Clapperboard, Users, MapPin, Palette, Clock } from 'lucide-react'

interface CreativeBriefData {
  title: string
  logline: string
  characters?: string[]
  setting?: string
  visualStyle?: string
  duration?: string
  synopsis?: string
}

interface CreativeBriefCardProps {
  brief: CreativeBriefData
  onApprove?: () => void
  onEdit?: () => void
  className?: string
}

const CreativeBriefCard: React.FC<CreativeBriefCardProps> = ({
  brief,
  onApprove,
  onEdit,
  className,
}) => {
  const [expandedSections, setExpandedSections] = useState<Set<string>>(new Set(['title', 'logline']))

  const toggleSection = (section: string) => {
    setExpandedSections((prev) => {
      const next = new Set(prev)
      if (next.has(section)) {
        next.delete(section)
      } else {
        next.add(section)
      }
      return next
    })
  }

  const sections = [
    { key: 'title', label: 'Title', icon: Clapperboard, value: brief.title },
    { key: 'logline', label: 'Logline', icon: Clapperboard, value: brief.logline },
    { key: 'characters', label: 'Characters', icon: Users, value: brief.characters?.join(', ') },
    { key: 'setting', label: 'Setting', icon: MapPin, value: brief.setting },
    { key: 'visualStyle', label: 'Visual Style', icon: Palette, value: brief.visualStyle },
    { key: 'duration', label: 'Duration', icon: Clock, value: brief.duration },
  ]

  return (
    <Card className={cn('max-w-lg', className)}>
      <CardHeader
        title="Creative Brief"
        subtitle="Review and approve your video concept"
        action={
          <Badge variant="info" size="sm">
            Draft
          </Badge>
        }
      />
      <CardBody>
        <div className="space-y-2">
          {sections.map(
            ({ key, label, icon: Icon, value }) =>
              value && (
                <div key={key} className="border border-surface-200 dark:border-surface-700 rounded-lg overflow-hidden">
                  <button
                    onClick={() => toggleSection(key)}
                    className="w-full flex items-center justify-between px-3 py-2 bg-surface-50 dark:bg-surface-800 hover:bg-surface-100 dark:hover:bg-surface-700 transition-colors"
                  >
                    <div className="flex items-center gap-2">
                      <Icon className="h-4 w-4 text-surface-500 dark:text-surface-400" />
                      <span className="text-sm font-medium text-surface-700 dark:text-surface-200">
                        {label}
                      </span>
                    </div>
                    {expandedSections.has(key) ? (
                      <ChevronUp className="h-4 w-4 text-surface-400 dark:text-surface-500" />
                    ) : (
                      <ChevronDown className="h-4 w-4 text-surface-400 dark:text-surface-500" />
                    )}
                  </button>
                  {expandedSections.has(key) && (
                    <div className="px-3 py-2 text-sm text-surface-600 dark:text-surface-300 bg-white dark:bg-surface-900">
                      {key === 'characters' && Array.isArray(brief.characters) ? (
                        <ul className="list-disc list-inside space-y-1">
                          {brief.characters.map((char, i) => (
                            <li key={i}>{char}</li>
                          ))}
                        </ul>
                      ) : (
                        value
                      )}
                    </div>
                  )}
                </div>
              )
          )}
        </div>
      </CardBody>
      <CardFooter>
        <Button variant="outline" size="sm" onClick={onEdit} leftIcon={<Edit3 className="h-4 w-4" />}>
          Edit
        </Button>
        <Button variant="primary" size="sm" onClick={onApprove} leftIcon={<Check className="h-4 w-4" />}>
          Approve
        </Button>
      </CardFooter>
    </Card>
  )
}

export { CreativeBriefCard }
export type { CreativeBriefData, CreativeBriefCardProps }