/**
 * CinematicCard - Dark card with warm hover effects
 * Premium card component for feature showcases
 */

import { motion } from 'framer-motion'
import { forwardRef } from 'react'

interface CinematicCardProps extends React.HTMLAttributes<HTMLDivElement> {
  variant?: 'solid' | 'glass' | 'elevated'
  padding?: 'sm' | 'md' | 'lg'
  hover?: boolean
  children: React.ReactNode
}

export const CinematicCard = forwardRef<HTMLDivElement, CinematicCardProps>(
  (
    {
      variant = 'solid',
      padding = 'md',
      hover = true,
      children,
      className = '',
      ...props
    },
    ref
  ) => {
    const variants = {
      solid: 'cinematic-card',
      glass: 'cinematic-card-glass',
      elevated: 'cinematic-card shadow-cinematic'
    }

    const paddings = {
      sm: 'p-4',
      md: 'p-6 lg:p-8',
      lg: 'p-8 lg:p-12'
    }

    return (
      <motion.div
        ref={ref}
        className={`rounded-2xl ${variants[variant]} ${paddings[padding]} ${className}`}
        whileHover={hover ? { y: -4 } : undefined}
        transition={{ duration: 0.3, ease: [0.4, 0, 0.2, 1] }}
        {...(props as any)}
      >
        {children}
      </motion.div>
    )
  }
)

CinematicCard.displayName = 'CinematicCard'

// Icon wrapper for cards
export function CardIcon({
  children,
  className = ''
}: {
  children: React.ReactNode
  className?: string
}) {
  return (
    <div
      className={`w-12 h-12 rounded-xl flex items-center justify-center
        bg-gradient-to-br from-champagne/15 to-champagne/5
        border border-champagne/20 ${className}`}
    >
      {children}
    </div>
  )
}
