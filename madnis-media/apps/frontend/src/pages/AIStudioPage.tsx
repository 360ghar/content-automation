import { useNavigate } from 'react-router-dom'
import { Sparkles, MessageSquare, Clapperboard, Wand2 } from 'lucide-react'
import { Card, CardBody, CardHeader } from '../components/ui/Card'
import { Button } from '../components/ui/Button'

const studioTools = [
  {
    title: 'Idea Generator',
    description: 'Start from a rough concept and refine it into a production-ready brief.',
    icon: MessageSquare,
    actionLabel: 'Start ideation',
    actionPath: '/project/new',
  },
  {
    title: 'Scene Builder',
    description: 'Build and iterate scene structure directly in project chat.',
    icon: Clapperboard,
    actionLabel: 'Open projects',
    actionPath: '/videos',
  },
  {
    title: 'Prompt Lab',
    description: 'Experiment with style and prompt direction for visual generation.',
    icon: Wand2,
    actionLabel: 'Explore templates',
    actionPath: '/templates',
  },
]

export function AIStudioPage() {
  const navigate = useNavigate()

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-2">
        <Sparkles className="h-6 w-6 text-primary-600 dark:text-primary-400" />
        <h1 className="text-2xl font-semibold text-surface-900 dark:text-surface-100">AI Studio</h1>
      </div>
      <p className="text-sm text-surface-500 dark:text-surface-400">Choose a workflow and jump directly into creation.</p>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
        {studioTools.map((tool) => {
          const Icon = tool.icon
          return (
            <Card key={tool.title} hover>
              <CardHeader
                title={tool.title}
                action={<Icon className="h-5 w-5 text-primary-600 dark:text-primary-400" />}
              />
              <CardBody>
                <p className="mb-4 text-sm text-surface-600 dark:text-surface-300">{tool.description}</p>
                <Button size="sm" onClick={() => navigate(tool.actionPath)}>
                  {tool.actionLabel}
                </Button>
              </CardBody>
            </Card>
          )
        })}
      </div>
    </div>
  )
}
