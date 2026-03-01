import { Button } from '../ui/Button'

interface EmptyStateProps {
  onCreateFirst: () => void
}

const exampleIdeas = [
  {
    icon: '🎬',
    title: 'Short Film',
    description: 'A 3-minute animated story about a robot learning to paint',
  },
  {
    icon: '📊',
    title: 'Product Demo',
    description: 'A 90-second explainer video for your SaaS product',
  },
  {
    icon: '📚',
    title: 'Educational',
    description: 'An engaging lesson about the water cycle for students',
  },
  {
    icon: '🎮',
    title: 'Game Trailer',
    description: 'A cinematic trailer for your indie game project',
  },
]

export function EmptyState({ onCreateFirst }: EmptyStateProps) {
  return (
    <div className="text-center py-16">
      <div className="w-24 h-24 mx-auto mb-6 rounded-full bg-gradient-to-br from-surface-100 to-surface-200 dark:from-surface-800 dark:to-surface-700 flex items-center justify-center">
        <svg className="w-12 h-12 text-surface-400 dark:text-surface-500" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M15 10l4.553-2.276A1 1 0 0121 8.618v6.764a1 1 0 01-1.447.894L15 14M5 18h8a2 2 0 002-2V8a2 2 0 00-2-2H5a2 2 0 00-2 2v8a2 2 0 002 2z" />
        </svg>
      </div>
      
      <h3 className="text-xl font-semibold text-surface-900 dark:text-surface-100 mb-2">
        No projects yet
      </h3>
      <p className="text-surface-500 dark:text-surface-400 mb-8 max-w-md mx-auto">
        Create your first video project and let our AI help bring your ideas to life.
      </p>
      
      <Button
        onClick={onCreateFirst}
        variant="primary"
        size="lg"
        leftIcon={
          <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4" />
          </svg>
        }
      >
        Create your first video
      </Button>
      
      <div className="mt-12 pt-8 border-t border-surface-200 dark:border-surface-800">
        <p className="text-sm text-surface-500 dark:text-surface-400 mb-6">
          Not sure where to start? Here are some ideas:
        </p>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 max-w-4xl mx-auto">
          {exampleIdeas.map((idea, index) => (
            <button
              key={index}
              onClick={onCreateFirst}
              className="p-4 rounded-xl border border-surface-200 dark:border-surface-800 bg-white dark:bg-surface-900 text-left hover:border-primary-300 dark:hover:border-primary-700 hover:shadow-soft transition-all duration-200"
            >
              <div className="text-2xl mb-2">{idea.icon}</div>
              <h4 className="font-medium text-surface-900 dark:text-surface-100 mb-1">
                {idea.title}
              </h4>
              <p className="text-sm text-surface-500 dark:text-surface-400 line-clamp-2">
                {idea.description}
              </p>
            </button>
          ))}
        </div>
      </div>
    </div>
  )
}