/**
 * LensFlare - Anamorphic lens flare effect
 * Creates cinematic horizontal light streaks
 */

import { motion } from 'framer-motion'

interface LensFlareProps {
  className?: string
  delay?: number
}

export function LensFlare({ className = '', delay = 0 }: LensFlareProps) {
  return (
    <motion.div
      className={`lens-flare ${className}`}
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{ delay, duration: 1 }}
      aria-hidden="true"
    />
  )
}

export function LensFlareSet() {
  return (
    <div className="absolute inset-0 overflow-hidden pointer-events-none" aria-hidden="true">
      <div className="lens-flare lens-flare-horizontal" />
      <div className="lens-flare lens-flare-secondary" />
    </div>
  )
}
