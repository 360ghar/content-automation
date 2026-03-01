import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Card, CardBody, CardFooter, CardHeader } from '../components/ui/Card'
import { Button } from '../components/ui/Button'
import { useProjectStore } from '../stores/projectStore'

const templates = [
  {
    id: 'product-launch',
    name: 'Product Launch',
    description: 'A short launch video with problem, solution, and CTA.',
    prompt: 'Create a product launch video with a clear hook, feature highlights, and a strong CTA.',
  },
  {
    id: 'social-ad',
    name: 'Social Ad',
    description: 'Fast-paced ad format optimized for social platforms.',
    prompt: 'Create a short social ad with quick cuts, bold captions, and a conversion-focused ending.',
  },
  {
    id: 'explainer',
    name: 'Explainer',
    description: 'Structured explainer style with a professional tone.',
    prompt: 'Create an explainer video that breaks down the topic in clear, engaging scenes.',
  },
]

export function TemplatesPage() {
  const navigate = useNavigate()
  const { createProject } = useProjectStore()
  const [loadingTemplateId, setLoadingTemplateId] = useState<string | null>(null)

  const handleUseTemplate = async (template: (typeof templates)[number]) => {
    setLoadingTemplateId(template.id)
    try {
      const project = await createProject({
        name: `${template.name} Project`,
        description: template.prompt,
      })
      navigate(`/project/${project.id}`)
    } finally {
      setLoadingTemplateId(null)
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-surface-900 dark:text-surface-100">Templates</h1>
        <p className="text-sm text-surface-500 dark:text-surface-400">Start quickly with reusable production templates.</p>
      </div>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
        {templates.map((template) => (
          <Card key={template.id} hover>
            <CardHeader title={template.name} />
            <CardBody>
              <p className="text-sm text-surface-600 dark:text-surface-300">{template.description}</p>
            </CardBody>
            <CardFooter>
              <Button
                fullWidth
                loading={loadingTemplateId === template.id}
                onClick={() => handleUseTemplate(template)}
              >
                Use template
              </Button>
            </CardFooter>
          </Card>
        ))}
      </div>
    </div>
  )
}
