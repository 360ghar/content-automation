/**
 * DiagonalSection - Angled section wrapper with clip-path
 * Creates dynamic section transitions
 */

import { motion } from 'framer-motion'

interface DiagonalSectionProps {
  children: React.ReactNode
  className?: string
  variant?: 'top' | 'bottom' | 'both' | 'skew'
  innerClassName?: string
  bgColor?: string
}

export function DiagonalSection({
  children,
  className = '',
  variant = 'both',
  innerClassName = '',
  bgColor = 'bg-obsidian'
}: DiagonalSectionProps) {
  const clipVariants = {
    top: 'section-diagonal-top',
    bottom: 'section-diagonal-bottom',
    both: 'section-diagonal-both',
    skew: 'section-skew'
  }

  if (variant === 'skew') {
    return (
      <div className={`${clipVariants[variant]} ${bgColor} ${className}`}>
        <div className={innerClassName}>
          {children}
        </div>
      </div>
    )
  }

  return (
    <section className={`${clipVariants[variant]} ${bgColor} ${className}`}>
      <div className={innerClassName}>
        {children}
      </div>
    </section>
  )
}

// Simple section with animated entrance
export function AnimatedSection({
  children,
  className = '',
  id
}: {
  children: React.ReactNode
  className?: string
  id?: string
}) {
  return (
    <motion.section
      id={id}
      className={className}
      initial={{ opacity: 0 }}
      whileInView={{ opacity: 1 }}
      viewport={{ once: true, margin: '-100px' }}
      transition={{ duration: 0.6 }}
    >
      {children}
    </motion.section>
  )
}
