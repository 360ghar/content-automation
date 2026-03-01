/**
 * ApertureAnimation - Camera iris entrance animation
 * Creates a cinematic aperture opening effect
 */

import { motion } from 'framer-motion'

interface ApertureAnimationProps {
  size?: number
  className?: string
}

export function ApertureAnimation({ size = 300, className = '' }: ApertureAnimationProps) {
  const rings = 6
  const center = size / 2

  return (
    <motion.div
      className={`relative ${className}`}
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{ duration: 0.5 }}
    >
      <svg
        width={size}
        height={size}
        viewBox={`0 0 ${size} ${size}`}
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
      >
        {/* Outer glow */}
        <motion.circle
          cx={center}
          cy={center}
          r={center - 10}
          stroke="url(#apertureGradient)"
          strokeWidth="2"
          fill="none"
          initial={{ opacity: 0, scale: 0 }}
          animate={{ opacity: 0.3, scale: 1 }}
          transition={{ duration: 1.5, ease: [0.4, 0, 0.2, 1] }}
        />

        {/* Aperture rings */}
        {Array.from({ length: rings }).map((_, i) => {
          const radius = center - 20 - i * 20
          const rotation = i * 30
          return (
            <motion.circle
              key={i}
              cx={center}
              cy={center}
              r={radius}
              stroke="#D4A853"
              strokeWidth="1"
              fill="none"
              strokeDasharray={i % 2 === 0 ? '10 5' : 'none'}
              initial={{ opacity: 0, scale: 0, rotate: 0 }}
              animate={{
                opacity: 0.6 - i * 0.08,
                scale: 1,
                rotate: rotation + 180
              }}
              transition={{
                delay: i * 0.1,
                duration: 1.2,
                ease: [0.4, 0, 0.2, 1]
              }}
              style={{ transformOrigin: 'center' }}
            />
          )
        })}

        {/* Center point */}
        <motion.circle
          cx={center}
          cy={center}
          r="4"
          fill="#D4A853"
          initial={{ opacity: 0, scale: 0 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ delay: 0.8, duration: 0.5 }}
        />

        {/* Gradient definition */}
        <defs>
          <radialGradient id="apertureGradient" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="#E8C547" stopOpacity="0.8" />
            <stop offset="50%" stopColor="#D4A853" stopOpacity="0.5" />
            <stop offset="100%" stopColor="#B8860B" stopOpacity="0.2" />
          </radialGradient>
        </defs>
      </svg>

      {/* Rotating blade indicators */}
      <motion.div
        className="absolute inset-0"
        initial={{ rotate: 0 }}
        animate={{ rotate: 360 }}
        transition={{ duration: 20, repeat: Infinity, ease: 'linear' }}
      >
        {Array.from({ length: 8 }).map((_, i) => (
          <motion.div
            key={i}
            className="absolute top-1/2 left-1/2 w-px h-16 bg-gradient-to-b from-champagne/30 to-transparent"
            style={{
              transformOrigin: 'center top',
              transform: `rotate(${i * 45}deg) translateY(-${size / 2 - 40}px)`
            }}
            initial={{ opacity: 0 }}
            animate={{ opacity: 0.4 }}
            transition={{ delay: 1 + i * 0.05 }}
          />
        ))}
      </motion.div>
    </motion.div>
  )
}

export function ApertureBackground({ className = '' }: { className?: string }) {
  return (
    <div className={`absolute inset-0 flex items-center justify-center pointer-events-none ${className}`}>
      <ApertureAnimation size={600} />
    </div>
  )
}
