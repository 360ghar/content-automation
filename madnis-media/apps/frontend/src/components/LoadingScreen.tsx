import React, { useEffect, useState } from 'react'
import { cn } from '@/lib/utils'

interface LoadingScreenProps {
  message?: string
  className?: string
}

const LoadingScreen: React.FC<LoadingScreenProps> = ({
  message = 'Loading...',
  className,
}) => {
  const [dots, setDots] = useState('')

  useEffect(() => {
    const interval = setInterval(() => {
      setDots((prev) => (prev.length >= 3 ? '' : prev + '.'))
    }, 400)

    return () => clearInterval(interval)
  }, [])

  return (
    <div
      className={cn(
        'fixed inset-0 flex flex-col items-center justify-center',
        'bg-white dark:bg-dark-bg z-50',
        className
      )}
    >
      <div className="relative mb-8">
        <LogoAnimation />
      </div>

      <div className="flex flex-col items-center gap-2">
        <LoadingDots />
        <p className="text-neutral-500 dark:text-neutral-400 text-sm animate-pulse">
          {message}
          <span className="inline-block w-4 text-left">{dots}</span>
        </p>
      </div>
    </div>
  )
}

const LogoAnimation: React.FC = () => {
  return (
    <div className="relative w-16 h-16">
      <div className="absolute inset-0 rounded-xl bg-gradient-to-br from-primary-500 to-primary-600 animate-pulse" />
      <div className="absolute inset-1 rounded-lg bg-white dark:bg-dark-bg flex items-center justify-center">
        <svg
          viewBox="0 0 32 32"
          className="w-8 h-8 text-primary-500"
          fill="currentColor"
        >
          <path d="M16 2L4 8v16l12 6 12-6V8L16 2zm0 2.5l9 4.5v11l-9 4.5-9-4.5V9l9-4.5z" />
          <path d="M16 10l-4 2v4l4 2 4-2v-4l-4-2zm0 2l2 1v2l-2 1-2-1v-2l2-1z" />
        </svg>
      </div>

      <div className="absolute -inset-4 rounded-full border-2 border-primary-500/30 animate-[spin_3s_linear_infinite]" />
      <div className="absolute -inset-8 rounded-full border border-primary-500/20 animate-[spin_5s_linear_infinite_reverse]" />
    </div>
  )
}

const LoadingDots: React.FC = () => {
  return (
    <div className="flex gap-1.5">
      {[0, 1, 2].map((i) => (
        <div
          key={i}
          className="w-2 h-2 rounded-full bg-primary-500"
          style={{
            animation: 'bounce 1.4s ease-in-out infinite',
            animationDelay: `${i * 0.16}s`,
          }}
        />
      ))}
    </div>
  )
}

export { LoadingScreen }
