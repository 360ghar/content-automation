import { cn } from '../../lib/utils'
import { Button } from '../ui/Button'

interface HeroSectionProps {
  onNewProject: () => void
  hasProjects: boolean
}

const examplePrompts = [
  "A space explorer discovers an alien planet with ancient ruins",
  "An animated story about a robot learning to paint",
  "A product demo for an AI analytics platform",
  "An educational video about the water cycle for kids",
]

export function HeroSection({ onNewProject, hasProjects }: HeroSectionProps) {
  return (
    <div className={cn(
      "relative overflow-hidden rounded-2xl",
      "bg-gradient-to-br from-primary-500 via-primary-600 to-primary-700",
      "dark:from-primary-900 dark:via-primary-800 dark:to-primary-900",
      hasProjects ? "py-8 px-8" : "py-16 px-8"
    )}>
      <div className="absolute inset-0 bg-[url('data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iNjAiIGhlaWdodD0iNjAiIHZpZXdCb3g9IjAgMCA2MCA2MCIgeG1sbnM9Imh0dHA6Ly93d3cudzMub3JnLzIwMDAvc3ZnIj48ZyBmaWxsPSJub25lIiBmaWxsLXJ1bGU9ImV2ZW5vZGQiPjxnIGZpbGw9IiNmZmYiIGZpbGwtb3BhY2l0eT0iMC4wNSI+PGNpcmNsZSBjeD0iMzAiIGN5PSIzMCIgcj0iMiIvPjwvZz48L2c+PC9zdmc+')] opacity-50" />
      
      <div className="relative z-10">
        <div className="flex flex-col md:flex-row items-center justify-between gap-6">
          <div className="text-center md:text-left">
            <h2 className={cn(
              "font-bold text-white dark:text-surface-100 mb-2",
              hasProjects ? "text-2xl" : "text-4xl"
            )}>
              Turn your ideas into videos
            </h2>
            <p className="text-white/80 dark:text-surface-200/80 max-w-lg">
              Describe your video idea and we'll bring it to life. No video editing experience required.
            </p>
          </div>
          
          <Button
            onClick={onNewProject}
            variant="secondary"
            size="lg"
            className="bg-white dark:bg-surface-900 text-primary-600 dark:text-primary-400 hover:bg-surface-50 dark:hover:bg-surface-800 shrink-0"
            leftIcon={
              <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4" />
              </svg>
            }
          >
            New Project
          </Button>
        </div>

        {!hasProjects && (
          <div className="mt-8 pt-6 border-t border-white/20 dark:border-surface-600/20">
            <p className="text-white/60 dark:text-surface-200/60 text-sm mb-3">Try one of these ideas:</p>
            <div className="flex flex-wrap gap-2">
              {examplePrompts.map((prompt, index) => (
                <button
                  key={index}
                  onClick={onNewProject}
                  className="px-3 py-1.5 bg-white/10 hover:bg-white/20 dark:bg-surface-700/30 dark:hover:bg-surface-700/50 text-white/90 dark:text-surface-200/90 text-sm rounded-full transition-colors"
                >
                  {prompt}
                </button>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  )
}