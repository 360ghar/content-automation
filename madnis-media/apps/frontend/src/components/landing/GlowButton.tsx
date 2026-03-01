/**
 * GlowButton - Champagne-glow CTA button variant
 * Premium button with warm metallic glow effects
 */

import { motion } from 'framer-motion'
import { forwardRef } from 'react'

interface GlowButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'secondary' | 'ghost'
  size?: 'sm' | 'md' | 'lg'
  children: React.ReactNode
  icon?: React.ReactNode
  iconPosition?: 'left' | 'right'
}

export const GlowButton = forwardRef<HTMLButtonElement, GlowButtonProps>(
  (
    {
      variant = 'primary',
      size = 'md',
      children,
      icon,
      iconPosition = 'right',
      className = '',
      ...props
    },
    ref
  ) => {
    const baseStyles = 'relative overflow-hidden font-semibold transition-all duration-400 inline-flex items-center justify-center gap-2'

    const variants = {
      primary: 'btn-champagne',
      secondary: 'btn-ghost-champagne',
      ghost: 'bg-transparent text-pearl hover:text-champagne'
    }

    const sizes = {
      sm: 'px-4 py-2 text-sm rounded-lg',
      md: 'px-6 py-3 text-base rounded-xl',
      lg: 'px-8 py-4 text-lg rounded-xl'
    }

    return (
      <motion.button
        ref={ref}
        className={`${baseStyles} ${variants[variant]} ${sizes[size]} ${className}`}
        whileHover={{ scale: 1.02 }}
        whileTap={{ scale: 0.98 }}
        {...(props as any)}
      >
        {icon && iconPosition === 'left' && (
          <motion.span
            className="inline-flex"
            initial={{ x: 0 }}
            whileHover={{ x: -4 }}
          >
            {icon}
          </motion.span>
        )}
        {children}
        {icon && iconPosition === 'right' && (
          <motion.span
            className="inline-flex"
            initial={{ x: 0 }}
            whileHover={{ x: 4 }}
          >
            {icon}
          </motion.span>
        )}
      </motion.button>
    )
  }
)

GlowButton.displayName = 'GlowButton'
