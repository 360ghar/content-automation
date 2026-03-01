/**
 * ParallaxLayer - Framer Motion scroll-based parallax wrapper
 * Creates depth through scroll-driven motion
 */

import { motion, useScroll, useTransform } from 'framer-motion'
import { useRef } from 'react'

interface ParallaxLayerProps {
  children: React.ReactNode
  className?: string
  speed?: number // -1 to 1, negative = faster, positive = slower
  direction?: 'vertical' | 'horizontal'
}

export function ParallaxLayer({
  children,
  className = '',
  speed = 0.5,
  direction = 'vertical'
}: ParallaxLayerProps) {
  const ref = useRef<HTMLDivElement>(null)
  const { scrollYProgress } = useScroll({
    target: ref,
    offset: ['start end', 'end start']
  })

  const movement = useTransform(
    scrollYProgress,
    [0, 1],
    direction === 'vertical' ? [100 * speed, -100 * speed] : [-100 * speed, 100 * speed]
  )

  return (
    <div ref={ref} className={`overflow-hidden ${className}`}>
      <motion.div
        style={{
          [direction === 'vertical' ? 'y' : 'x']: movement
        }}
      >
        {children}
      </motion.div>
    </div>
  )
}

// Background parallax for hero sections
export function ParallaxBackground({
  children,
  className = ''
}: {
  children: React.ReactNode
  className?: string
}) {
  const { scrollY } = useScroll()
  const y = useTransform(scrollY, [0, 500], [0, 150])
  const opacity = useTransform(scrollY, [0, 300], [1, 0])

  return (
    <motion.div
      className={`absolute inset-0 pointer-events-none ${className}`}
      style={{ y, opacity }}
    >
      {children}
    </motion.div>
  )
}

// Multi-layer parallax container
export function ParallaxContainer({
  children,
  className = ''
}: {
  children: React.ReactNode
  className?: string
}) {
  return (
    <div className={`relative ${className}`}>
      {children}
    </div>
  )
}
