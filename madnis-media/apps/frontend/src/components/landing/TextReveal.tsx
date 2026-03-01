/**
 * TextReveal - Staggered character/word reveal animation
 * Creates dramatic text entrance effects
 */

import { motion } from 'framer-motion'

interface TextRevealProps {
  text: string
  className?: string
  delay?: number
  staggerAmount?: number
  as?: 'h1' | 'h2' | 'h3' | 'p' | 'span'
  splitBy?: 'char' | 'word'
}

export function TextReveal({
  text,
  className = '',
  delay = 0,
  staggerAmount = 0.03,
  as: Component = 'span',
  splitBy = 'word'
}: TextRevealProps) {
  const items = splitBy === 'char' ? text.split('') : text.split(' ')

  const container = {
    hidden: { opacity: 0 },
    visible: {
      opacity: 1,
      transition: {
        delay,
        staggerChildren: staggerAmount
      }
    }
  }

  const child = {
    hidden: {
      opacity: 0,
      y: 20,
      filter: 'blur(10px)'
    },
    visible: {
      opacity: 1,
      y: 0,
      filter: 'blur(0px)',
      transition: {
        duration: 0.5,
        ease: [0.4, 0, 0.2, 1]
      }
    }
  }

  const MotionComponent = motion[Component] || motion.span

  return (
    <MotionComponent
      className={className}
      variants={container}
      initial="hidden"
      animate="visible"
      aria-label={text}
    >
      {items.map((item, i) => (
        <motion.span
          key={i}
          variants={child}
          className="inline-block"
          style={{ marginRight: splitBy === 'word' ? '0.25em' : undefined }}
        >
          {item}
          {splitBy === 'word' && i < items.length - 1 ? '\u00A0' : ''}
        </motion.span>
      ))}
    </MotionComponent>
  )
}

// Simplified animated text component
export function AnimatedText({
  children,
  className = '',
  delay = 0
}: {
  children: React.ReactNode
  className?: string
  delay?: number
}) {
  return (
    <motion.div
      className={className}
      initial={{ opacity: 0, y: 30, filter: 'blur(10px)' }}
      animate={{ opacity: 1, y: 0, filter: 'blur(0px)' }}
      transition={{ delay, duration: 0.8, ease: [0.4, 0, 0.2, 1] }}
    >
      {children}
    </motion.div>
  )
}
