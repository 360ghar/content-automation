/**
 * Marquee - Infinite horizontal scroll for social proof
 * Creates film credit-style scrolling content
 */

interface MarqueeProps {
  children: React.ReactNode
  className?: string
  speed?: number // seconds for one cycle
  direction?: 'left' | 'right'
  pauseOnHover?: boolean
}

export function Marquee({
  children,
  className = '',
  speed = 30,
  direction = 'left',
  pauseOnHover = true
}: MarqueeProps) {
  const animation = direction === 'left' ? 'marquee' : 'marqueeReverse'

  return (
    <div
      className={`marquee-container ${pauseOnHover ? 'hover:[&_.marquee-content]:pause' : ''} ${className}`}
    >
      <div
        className="marquee-content"
        style={{
          animation: `${animation} ${speed}s linear infinite`
        }}
      >
        {children}
        {/* Duplicate for seamless loop */}
        <div className="flex">
          {children}
        </div>
      </div>
    </div>
  )
}

// Brand/logo marquee
export function BrandMarquee({
  brands,
  className = ''
}: {
  brands: string[]
  className?: string
}) {
  return (
    <div className={`py-8 ${className}`}>
      <Marquee speed={40}>
        <div className="flex items-center gap-16 px-8">
          {brands.map((brand, i) => (
            <span
              key={i}
              className="font-serif text-2xl text-silver/50 whitespace-nowrap"
            >
              {brand}
            </span>
          ))}
        </div>
      </Marquee>
    </div>
  )
}

// Testimonial marquee
export function TestimonialMarquee({
  items,
  className = ''
}: {
  items: Array<{ quote: string; author: string; role: string }>
  className?: string
}) {
  return (
    <div className={`py-12 ${className}`}>
      <Marquee speed={60} direction="right">
        <div className="flex items-center gap-12 px-6">
          {items.map((item, i) => (
            <div
              key={i}
              className="flex-shrink-0 w-80 p-6 rounded-2xl bg-charcoal/50 border border-champagne/10"
            >
              <p className="text-pearl text-sm leading-relaxed mb-4">
                "{item.quote}"
              </p>
              <div className="text-sm">
                <span className="text-champagne font-medium">{item.author}</span>
                <span className="text-silver block">{item.role}</span>
              </div>
            </div>
          ))}
        </div>
      </Marquee>
    </div>
  )
}
