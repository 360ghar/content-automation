import { motion, useScroll, useTransform } from 'framer-motion'
import { useNavigate } from 'react-router-dom'
import { useAuthStore } from '../stores/authStore'
import {
  Film,
  Play,
  ArrowRight,
  Check,
  Zap,
  Layers,
  Clock,
  Shield,
  Video,
  Palette,
  FileVideo,
  Sparkles,
  Quote
} from 'lucide-react'
import {
  FilmGrain,
  LensFlareSet,
  ApertureAnimation,
  GlowButton,
  CinematicCard,
  CardIcon,
  AnimatedSection,
  ParallaxBackground,
  Marquee
} from '../components/landing'
import './landing.css'

// Animation variants
const fadeInUp = {
  hidden: { opacity: 0, y: 40, filter: 'blur(10px)' },
  visible: {
    opacity: 1,
    y: 0,
    filter: 'blur(0px)',
    transition: { duration: 0.8, ease: [0.4, 0, 0.2, 1] }
  }
}

const staggerContainer = {
  hidden: { opacity: 0 },
  visible: {
    opacity: 1,
    transition: { staggerChildren: 0.12, delayChildren: 0.1 }
  }
}

const scaleIn = {
  hidden: { opacity: 0, scale: 0.95 },
  visible: {
    opacity: 1,
    scale: 1,
    transition: { duration: 0.6, ease: [0.4, 0, 0.2, 1] }
  }
}

export function LandingPage() {
  const navigate = useNavigate()
  const { isAuthenticated, session } = useAuthStore()
  const isLoggedIn = isAuthenticated || !!session?.access_token

  const { scrollYProgress } = useScroll()
  const heroOpacity = useTransform(scrollYProgress, [0, 0.2], [1, 0])
  const heroScale = useTransform(scrollYProgress, [0, 0.2], [1, 0.95])

  const handleGetStarted = () => navigate('/signup')
  const handleLogin = () => navigate('/login')
  const handleGoToDashboard = () => navigate('/dashboard')

  const scrollToSection = (id: string) => {
    document.getElementById(id)?.scrollIntoView({ behavior: 'smooth' })
  }

  return (
    <div className="landing-page min-h-screen bg-void">
      {/* Film Grain Overlay */}
      <FilmGrain />

      {/* Navigation */}
      <motion.nav
        initial={{ y: -100, opacity: 0 }}
        animate={{ y: 0, opacity: 1 }}
        transition={{ duration: 0.8, delay: 0.5 }}
        className="fixed top-0 left-0 right-0 z-50 nav-cinematic"
      >
        <div className="max-w-7xl mx-auto px-6 lg:px-8">
          <div className="flex items-center justify-between h-20">
            {/* Logo */}
            <motion.div
              className="flex items-center gap-3 cursor-pointer group"
              whileHover={{ scale: 1.02 }}
              onClick={() => window.scrollTo({ top: 0, behavior: 'smooth' })}
            >
              <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-champagne to-champagne-dark flex items-center justify-center glow-warm">
                <Film className="w-5 h-5 text-void" />
              </div>
              <span className="font-serif text-2xl text-pearl group-hover:text-champagne transition-colors">
                Madnis
              </span>
            </motion.div>

            {/* Nav Links */}
            <div className="hidden md:flex items-center gap-8">
              {[
                { label: 'Features', id: 'features' },
                { label: 'How It Works', id: 'how-it-works' },
                { label: 'Pricing', id: 'pricing' }
              ].map((item) => (
                <button
                  key={item.label}
                  onClick={() => scrollToSection(item.id)}
                  className="nav-link"
                >
                  {item.label}
                </button>
              ))}
            </div>

            {/* CTA Buttons */}
            <div className="flex items-center gap-4">
              {isLoggedIn ? (
                <GlowButton onClick={handleGoToDashboard} icon={<ArrowRight className="w-4 h-4" />}>
                  Dashboard
                </GlowButton>
              ) : (
                <>
                  <button
                    onClick={handleLogin}
                    className="nav-link hidden sm:block"
                  >
                    Log in
                  </button>
                  <GlowButton onClick={handleGetStarted}>
                    Get Started
                  </GlowButton>
                </>
              )}
            </div>
          </div>
        </div>
      </motion.nav>

      {/* Hero Section */}
      <motion.section
        style={{ opacity: heroOpacity, scale: heroScale }}
        className="relative min-h-screen flex items-center overflow-hidden pt-20"
      >
        {/* Background Elements */}
        <div className="absolute inset-0 bg-mesh-cinematic" />
        <ParallaxBackground>
          <div className="absolute inset-0 volumetric-light" />
        </ParallaxBackground>
        <LensFlareSet />

        {/* Content */}
        <div className="relative z-10 w-full max-w-7xl mx-auto px-6 lg:px-8 py-20 lg:py-32">
          <div className="grid lg:grid-cols-5 gap-12 lg:gap-8 items-center">
            {/* Text Content - Left Side */}
            <motion.div
              variants={staggerContainer}
              initial="hidden"
              animate="visible"
              className="lg:col-span-3 text-center lg:text-left"
            >
              {/* Badge */}
              <motion.div variants={fadeInUp} className="mb-8">
                <span className="inline-flex items-center gap-2 px-4 py-2 rounded-full glass-dark text-xs font-medium text-champagne">
                  <Sparkles className="w-3.5 h-3.5" />
                  Now in Private Beta
                </span>
              </motion.div>

              {/* Main Headline */}
              <motion.h1
                variants={fadeInUp}
                className="hero-headline text-5xl sm:text-6xl lg:text-7xl xl:text-8xl text-pearl mb-8"
              >
                Stories That
                <br />
                <span className="text-gradient-champagne">Stay True.</span>
              </motion.h1>

              {/* Subheadline */}
              <motion.p
                variants={fadeInUp}
                className="hero-subheadline mx-auto lg:mx-0 mb-12"
              >
                From frame one to frame none. The first AI video platform that maintains
                perfect character consistency across every shot.
              </motion.p>

              {/* CTA Buttons */}
              <motion.div
                variants={fadeInUp}
                className="flex flex-col sm:flex-row items-center justify-center lg:justify-start gap-4"
              >
                {isLoggedIn ? (
                  <GlowButton
                    size="lg"
                    onClick={handleGoToDashboard}
                    icon={<ArrowRight className="w-5 h-5" />}
                  >
                    Go to Dashboard
                  </GlowButton>
                ) : (
                  <>
                    <GlowButton
                      size="lg"
                      onClick={handleGetStarted}
                      icon={<ArrowRight className="w-5 h-5" />}
                    >
                      Start Creating Free
                    </GlowButton>
                    <GlowButton
                      size="lg"
                      variant="secondary"
                      icon={<Play className="w-5 h-5" />}
                      iconPosition="left"
                    >
                      Watch Reel
                    </GlowButton>
                  </>
                )}
              </motion.div>

              {/* Social Proof */}
              <motion.div variants={fadeInUp} className="mt-16 flex items-center justify-center lg:justify-start gap-8">
                <div className="flex -space-x-3">
                  {[1, 2, 3, 4, 5].map((i) => (
                    <div
                      key={i}
                      className="w-10 h-10 rounded-full bg-gradient-to-br from-champagne/40 to-champagne-dark/40 border-2 border-void ring-1 ring-champagne/20"
                    />
                  ))}
                </div>
                <div className="text-sm">
                  <span className="text-pearl font-medium">2,400+</span>
                  <span className="text-silver"> creators already on board</span>
                </div>
              </motion.div>
            </motion.div>

            {/* Aperture Animation - Right Side */}
            <motion.div
              variants={scaleIn}
              initial="hidden"
              animate="visible"
              className="lg:col-span-2 flex justify-center lg:justify-end"
            >
              <div className="relative">
                <ApertureAnimation size={400} />
              </div>
            </motion.div>
          </div>
        </div>

        {/* Scroll Indicator */}
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 2 }}
          className="absolute bottom-8 left-1/2 -translate-x-1/2 flex flex-col items-center gap-2"
        >
          <span className="text-xs text-silver tracking-widest uppercase">Scroll</span>
          <motion.div
            animate={{ y: [0, 8, 0] }}
            transition={{ duration: 1.5, repeat: Infinity }}
            className="w-px h-8 bg-gradient-to-b from-champagne/50 to-transparent"
          />
        </motion.div>
      </motion.section>

      {/* Trust Bar */}
      <section className="relative py-12 bg-obsidian border-y border-champagne/10">
        <div className="max-w-7xl mx-auto px-6 lg:px-8">
          <p className="text-center text-xs text-silver mb-8 tracking-widest uppercase">
            Trusted by creative teams at
          </p>
          <Marquee speed={35}>
            <div className="flex items-center gap-20 px-10">
              {['Netflix', 'Spotify', 'Adobe', 'Nike', 'Tesla', 'Warner Bros', 'Universal'].map((brand) => (
                <span key={brand} className="font-serif text-2xl text-silver/40 whitespace-nowrap">
                  {brand}
                </span>
              ))}
            </div>
          </Marquee>
        </div>
      </section>

      {/* Problem/Solution Section */}
      <AnimatedSection id="features" className="relative py-32 overflow-hidden">
        <div className="max-w-7xl mx-auto px-6 lg:px-8">
          <motion.div
            initial="hidden"
            whileInView="visible"
            viewport={{ once: true, margin: '-100px' }}
            variants={staggerContainer}
            className="grid lg:grid-cols-2 gap-16 items-center"
          >
            {/* Left - The Problem */}
            <motion.div variants={fadeInUp} className="space-y-6">
              <span className="text-champagne text-sm font-semibold tracking-widest uppercase">
                The Problem
              </span>
              <h2 className="font-serif text-4xl lg:text-5xl text-pearl leading-tight">
                AI video that forgets
                <br />
                <span className="text-silver">what your character looks like</span>
              </h2>
              <p className="text-lg text-silver leading-relaxed">
                Every existing AI video tool suffers from the same fatal flaw: characters morph
                between frames, backgrounds shift inexplicably, and your story falls apart.
              </p>
              <div className="flex items-center gap-4 p-4 rounded-xl bg-red-500/5 border border-red-500/10">
                <div className="w-10 h-10 rounded-lg bg-red-500/10 flex items-center justify-center">
                  <Shield className="w-5 h-5 text-red-400" />
                </div>
                <p className="text-sm text-silver">
                  <span className="text-red-400 font-medium">Inconsistency kills engagement.</span>
                  {' '}Viewers notice when faces change.
                </p>
              </div>
            </motion.div>

            {/* Right - The Solution */}
            <motion.div variants={fadeInUp} className="relative">
              <div className="absolute -inset-4 bg-gradient-to-r from-champagne/10 to-champagne-dark/5 rounded-3xl blur-2xl opacity-50" />
              <CinematicCard variant="glass" padding="lg">
                <div className="flex items-center gap-4 mb-6">
                  <CardIcon>
                    <Sparkles className="w-6 h-6 text-champagne" />
                  </CardIcon>
                  <span className="text-champagne text-sm font-semibold tracking-widest uppercase">
                    The Madnis Solution
                  </span>
                </div>
                <h3 className="font-serif text-2xl text-pearl mb-6">
                  Build an asset library before a single frame
                </h3>
                <ul className="space-y-4">
                  {[
                    'Canonical character references generated first',
                    'Environment backgrounds locked in place',
                    'Props and wardrobe catalogued',
                    'Every shot references the same assets'
                  ].map((item, i) => (
                    <li key={i} className="flex items-start gap-3">
                      <div className="w-5 h-5 rounded-full bg-champagne/20 flex items-center justify-center flex-shrink-0 mt-0.5">
                        <Check className="w-3 h-3 text-champagne" />
                      </div>
                      <span className="text-silver">{item}</span>
                    </li>
                  ))}
                </ul>
              </CinematicCard>
            </motion.div>
          </motion.div>
        </div>
      </AnimatedSection>

      {/* How It Works */}
      <section id="how-it-works" className="relative py-32 bg-graphite">
        <div className="absolute inset-0 volumetric-light opacity-30" />
        <div className="max-w-7xl mx-auto px-6 lg:px-8 relative z-10">
          <motion.div
            initial="hidden"
            whileInView="visible"
            viewport={{ once: true, margin: '-100px' }}
            variants={staggerContainer}
            className="text-center mb-20"
          >
            <motion.span variants={fadeInUp} className="text-champagne text-sm font-semibold tracking-widest uppercase">
              How It Works
            </motion.span>
            <motion.h2 variants={fadeInUp} className="mt-4 font-serif text-4xl lg:text-5xl text-pearl">
              From idea to video in 60 minutes
            </motion.h2>
          </motion.div>

          <div className="grid md:grid-cols-2 lg:grid-cols-4 gap-6">
            {[
              {
                icon: FileVideo,
                step: '01',
                title: 'Chat Your Idea',
                desc: 'Describe your story. Our AI asks the right questions.'
              },
              {
                icon: Palette,
                step: '02',
                title: 'Approve Brief',
                desc: 'Review the creative brief. Adjust tone and style.'
              },
              {
                icon: Layers,
                step: '03',
                title: 'Build Assets',
                desc: 'Generate characters, locations, and props first.'
              },
              {
                icon: Video,
                step: '04',
                title: 'Generate Video',
                desc: 'Watch your cinematic video come to life.'
              }
            ].map((item, i) => (
              <motion.div
                key={i}
                initial={{ opacity: 0, y: 30 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true }}
                transition={{ delay: i * 0.15, duration: 0.6 }}
                className="relative group"
              >
                <CinematicCard className="h-full">
                  <span className="font-serif text-5xl font-bold text-champagne/10 group-hover:text-champagne/20 transition-colors">
                    {item.step}
                  </span>
                  <CardIcon className="mt-4 mb-6 group-hover:bg-champagne/25 transition-colors">
                    <item.icon className="w-6 h-6 text-champagne" />
                  </CardIcon>
                  <h3 className="font-serif text-xl text-pearl mb-3">
                    {item.title}
                  </h3>
                  <p className="text-silver text-sm leading-relaxed">
                    {item.desc}
                  </p>
                </CinematicCard>
              </motion.div>
            ))}
          </div>
        </div>
      </section>

      {/* Features Grid */}
      <AnimatedSection className="relative py-32">
        <div className="max-w-7xl mx-auto px-6 lg:px-8">
          <motion.div
            initial="hidden"
            whileInView="visible"
            viewport={{ once: true, margin: '-100px' }}
            variants={staggerContainer}
            className="text-center mb-20"
          >
            <motion.span variants={fadeInUp} className="text-champagne text-sm font-semibold tracking-widest uppercase">
              Features
            </motion.span>
            <motion.h2 variants={fadeInUp} className="mt-4 font-serif text-4xl lg:text-5xl text-pearl">
              Everything you need to tell your story
            </motion.h2>
          </motion.div>

          {/* Asymmetric Feature Grid */}
          <div className="feature-grid-asymmetric">
            {/* Large Feature Card */}
            <motion.div
              variants={scaleIn}
              initial="hidden"
              whileInView="visible"
              viewport={{ once: true }}
              className="feature-large"
            >
              <CinematicCard padding="lg" className="h-full">
                <div className="flex flex-col lg:flex-row lg:items-center gap-8">
                  <div className="flex-1 space-y-4">
                    <CardIcon>
                      <Sparkles className="w-6 h-6 text-champagne" />
                    </CardIcon>
                    <h3 className="font-serif text-2xl text-pearl">
                      Character Consistency Engine
                    </h3>
                    <p className="text-silver leading-relaxed">
                      Our patent-pending system generates canonical character references
                      before creating a single shot. The result? The same face, the same
                      features, from every angle, in every frame.
                    </p>
                    <div className="flex items-center gap-2 text-champagne text-sm font-medium">
                      <Check className="w-4 h-4" />
                      <span>Same character across 10+ minute videos</span>
                    </div>
                  </div>
                  <div className="lg:w-72 h-48 rounded-xl bg-gradient-to-br from-champagne/10 to-champagne-dark/5 border border-champagne/10 flex items-center justify-center">
                    <div className="text-center">
                      <div className="flex justify-center -space-x-3 mb-4">
                        {[1, 2, 3].map((i) => (
                          <div
                            key={i}
                            className="w-12 h-12 rounded-full bg-gradient-to-br from-champagne to-champagne-dark border-2 border-void"
                          />
                        ))}
                      </div>
                      <p className="text-xs text-silver">Consistent across angles</p>
                    </div>
                  </div>
                </div>
              </CinematicCard>
            </motion.div>

            {/* Small Feature Cards */}
            <motion.div
              variants={scaleIn}
              initial="hidden"
              whileInView="visible"
              viewport={{ once: true }}
              className="feature-small"
            >
              <CinematicCard className="h-full group">
                <CardIcon className="mb-4 group-hover:bg-champagne/25 transition-colors">
                  <Layers className="w-5 h-5 text-champagne" />
                </CardIcon>
                <h3 className="font-serif text-lg text-pearl mb-2">Asset Library</h3>
                <p className="text-silver text-sm">
                  Characters, locations, props—all organized and referenceable.
                </p>
              </CinematicCard>
            </motion.div>

            <motion.div
              variants={scaleIn}
              initial="hidden"
              whileInView="visible"
              viewport={{ once: true }}
              transition={{ delay: 0.1 }}
              className="feature-small"
            >
              <CinematicCard className="h-full group">
                <CardIcon className="mb-4 group-hover:bg-champagne/25 transition-colors">
                  <Zap className="w-5 h-5 text-champagne" />
                </CardIcon>
                <h3 className="font-serif text-lg text-pearl mb-2">Real-time Pipeline</h3>
                <p className="text-silver text-sm">
                  Watch generation progress live. No more waiting blind.
                </p>
              </CinematicCard>
            </motion.div>

            <motion.div
              variants={scaleIn}
              initial="hidden"
              whileInView="visible"
              viewport={{ once: true }}
              transition={{ delay: 0.2 }}
              className="feature-medium"
            >
              <CinematicCard className="h-full group">
                <CardIcon className="mb-4 group-hover:bg-champagne/25 transition-colors">
                  <Clock className="w-5 h-5 text-champagne" />
                </CardIcon>
                <h3 className="font-serif text-lg text-pearl mb-2">60-Minute Turnaround</h3>
                <p className="text-silver text-sm">
                  From conversation to finished video in under an hour.
                </p>
              </CinematicCard>
            </motion.div>

            <motion.div
              variants={scaleIn}
              initial="hidden"
              whileInView="visible"
              viewport={{ once: true }}
              transition={{ delay: 0.3 }}
              className="feature-medium"
            >
              <CinematicCard className="h-full group">
                <CardIcon className="mb-4 group-hover:bg-champagne/25 transition-colors">
                  <Shield className="w-5 h-5 text-champagne" />
                </CardIcon>
                <h3 className="font-serif text-lg text-pearl mb-2">Three Checkpoints</h3>
                <p className="text-silver text-sm">
                  Approve brief, script, and assets—not every frame.
                </p>
              </CinematicCard>
            </motion.div>
          </div>
        </div>
      </AnimatedSection>

      {/* Testimonials */}
      <section className="relative py-32 bg-graphite">
        <div className="absolute inset-0 volumetric-light opacity-20" />
        <div className="max-w-7xl mx-auto px-6 lg:px-8 relative z-10">
          <motion.div
            initial="hidden"
            whileInView="visible"
            viewport={{ once: true }}
            variants={staggerContainer}
            className="text-center mb-16"
          >
            <motion.span variants={fadeInUp} className="text-champagne text-sm font-semibold tracking-widest uppercase">
              Testimonials
            </motion.span>
            <motion.h2 variants={fadeInUp} className="mt-4 font-serif text-4xl lg:text-5xl text-pearl">
              Loved by creators
            </motion.h2>
          </motion.div>

          <div className="grid md:grid-cols-3 gap-6">
            {[
              {
                quote: "Madnis solved the one problem that made AI video unusable for my clients. Character consistency is everything in storytelling.",
                author: "Sarah Chen",
                role: "Creative Director, Nexus Studios"
              },
              {
                quote: "We cut our pre-production time by 80%. What used to take weeks of storyboarding now takes an hour of conversation.",
                author: "Marcus Johnson",
                role: "VP Content, StreamFlow"
              },
              {
                quote: "The asset library approach is genius. I finally trust AI video enough to use it for client work.",
                author: "Elena Rodriguez",
                role: "Independent Filmmaker"
              }
            ].map((testimonial, i) => (
              <motion.div
                key={i}
                initial={{ opacity: 0, y: 30 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true }}
                transition={{ delay: i * 0.15, duration: 0.6 }}
              >
                <CinematicCard variant="glass" padding="lg" className="h-full">
                  <Quote className="w-8 h-8 text-champagne/30 mb-4" />
                  <p className="text-silver leading-relaxed mb-6">
                    "{testimonial.quote}"
                  </p>
                  <div>
                    <p className="font-serif text-pearl font-medium">{testimonial.author}</p>
                    <p className="text-sm text-silver">{testimonial.role}</p>
                  </div>
                </CinematicCard>
              </motion.div>
            ))}
          </div>
        </div>
      </section>

      {/* Pricing Section */}
      <AnimatedSection id="pricing" className="relative py-32">
        <div className="max-w-7xl mx-auto px-6 lg:px-8">
          <motion.div
            initial="hidden"
            whileInView="visible"
            viewport={{ once: true }}
            variants={staggerContainer}
            className="text-center mb-16"
          >
            <motion.span variants={fadeInUp} className="text-champagne text-sm font-semibold tracking-widest uppercase">
              Pricing
            </motion.span>
            <motion.h2 variants={fadeInUp} className="mt-4 font-serif text-4xl lg:text-5xl text-pearl">
              Simple, transparent pricing
            </motion.h2>
            <motion.p variants={fadeInUp} className="mt-4 text-silver max-w-2xl mx-auto">
              Start free. Scale as you grow. No hidden fees, no surprises.
            </motion.p>
          </motion.div>

          <div className="grid md:grid-cols-3 gap-6 max-w-5xl mx-auto">
            {[
              {
                name: 'Starter',
                price: '$0',
                period: 'forever',
                description: 'Perfect for exploring the platform',
                features: ['3 videos/month', '2-minute max length', '720p export', 'Community support'],
                cta: 'Get Started',
                popular: false
              },
              {
                name: 'Professional',
                price: '$49',
                period: '/month',
                description: 'For serious creators and small teams',
                features: ['Unlimited videos', '10-minute max length', '1080p export', 'Priority generation', 'Asset library (50 assets)', 'Email support'],
                cta: 'Start Free Trial',
                popular: true
              },
              {
                name: 'Studio',
                price: '$199',
                period: '/month',
                description: 'For production studios and agencies',
                features: ['Everything in Pro', '30-minute max length', '4K export', 'Custom model training', 'Unlimited assets', 'Dedicated support'],
                cta: 'Contact Sales',
                popular: false
              }
            ].map((plan, i) => (
              <motion.div
                key={i}
                initial={{ opacity: 0, y: 30 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true }}
                transition={{ delay: i * 0.15, duration: 0.6 }}
                className={`relative ${plan.popular ? 'md:-mt-4 md:mb-4' : ''}`}
              >
                {plan.popular && (
                  <span className="absolute -top-3 left-1/2 -translate-x-1/2 px-4 py-1 pricing-badge text-xs font-bold rounded-full z-10">
                    Most Popular
                  </span>
                )}
                <CinematicCard
                  variant={plan.popular ? 'glass' : 'solid'}
                  padding="lg"
                  className={`h-full ${plan.popular ? 'pricing-featured border-champagne/30' : ''}`}
                >
                  <h3 className="font-serif text-xl text-pearl">{plan.name}</h3>
                  <div className="mt-4 flex items-baseline gap-1">
                    <span className="font-serif text-4xl font-bold text-pearl">{plan.price}</span>
                    <span className="text-silver">{plan.period}</span>
                  </div>
                  <p className="mt-2 text-sm text-silver">{plan.description}</p>
                  <ul className="mt-6 space-y-3">
                    {plan.features.map((feature, j) => (
                      <li key={j} className="flex items-center gap-3 text-sm text-silver">
                        <Check className="w-4 h-4 text-champagne flex-shrink-0" />
                        {feature}
                      </li>
                    ))}
                  </ul>
                  <GlowButton
                    onClick={handleGetStarted}
                    variant={plan.popular ? 'primary' : 'secondary'}
                    className="mt-8 w-full"
                  >
                    {plan.cta}
                  </GlowButton>
                </CinematicCard>
              </motion.div>
            ))}
          </div>
        </div>
      </AnimatedSection>

      {/* Final CTA Section */}
      <section className="relative py-32 overflow-hidden">
        <div className="absolute inset-0 bg-mesh-cinematic" />
        <div className="absolute inset-0 volumetric-light" />
        <LensFlareSet />
        <div className="relative max-w-4xl mx-auto px-6 lg:px-8 text-center z-10">
          <motion.div
            initial="hidden"
            whileInView="visible"
            viewport={{ once: true }}
            variants={staggerContainer}
          >
            <motion.h2
              variants={fadeInUp}
              className="font-serif text-4xl lg:text-6xl text-pearl mb-6"
            >
              Ready to create
              <br />
              <span className="text-gradient-champagne">consistent stories?</span>
            </motion.h2>
            <motion.p
              variants={fadeInUp}
              className="text-lg text-silver mb-10 max-w-2xl mx-auto"
            >
              Join thousands of creators who are already making cinematic videos
              with characters that stay true from start to finish.
            </motion.p>
            <motion.div variants={fadeInUp}>
              {isLoggedIn ? (
                <GlowButton
                  size="lg"
                  onClick={handleGoToDashboard}
                  icon={<ArrowRight className="w-5 h-5" />}
                >
                  Go to Dashboard
                </GlowButton>
              ) : (
                <GlowButton
                  size="lg"
                  onClick={handleGetStarted}
                  icon={<ArrowRight className="w-5 h-5" />}
                >
                  Start Creating Free
                </GlowButton>
              )}
              {!isLoggedIn && (
                <p className="mt-6 text-sm text-silver">
                  No credit card required. Free forever plan available.
                </p>
              )}
            </motion.div>
          </motion.div>
        </div>
      </section>

      {/* Footer */}
      <footer className="relative py-16 border-t border-champagne/10">
        <div className="max-w-7xl mx-auto px-6 lg:px-8">
          <div className="grid md:grid-cols-4 gap-12 mb-12">
            {/* Brand */}
            <div className="md:col-span-2">
              <div className="flex items-center gap-3 mb-4">
                <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-champagne to-champagne-dark flex items-center justify-center">
                  <Film className="w-5 h-5 text-void" />
                </div>
                <span className="font-serif text-2xl text-pearl">Madnis</span>
              </div>
              <p className="text-silver max-w-sm leading-relaxed">
                The first AI video platform with true character consistency.
                Create cinematic stories that make sense, frame by frame.
              </p>
            </div>

            {/* Links */}
            <div>
              <h4 className="font-serif text-sm text-pearl mb-4">Product</h4>
              <ul className="space-y-3">
                {['Features', 'Pricing', 'API', 'Changelog'].map((item) => (
                  <li key={item}>
                    <a href="#" className="footer-link">{item}</a>
                  </li>
                ))}
              </ul>
            </div>

            <div>
              <h4 className="font-serif text-sm text-pearl mb-4">Company</h4>
              <ul className="space-y-3">
                {['About', 'Blog', 'Careers', 'Contact'].map((item) => (
                  <li key={item}>
                    <a href="#" className="footer-link">{item}</a>
                  </li>
                ))}
              </ul>
            </div>
          </div>

          {/* Bottom Bar */}
          <div className="pt-8 border-t border-champagne/10 flex flex-col sm:flex-row items-center justify-between gap-4">
            <p className="text-sm text-silver">
              © 2026 Madnis. All rights reserved.
            </p>
            <div className="flex items-center gap-6">
              {['Privacy', 'Terms', 'Security'].map((item) => (
                <a key={item} href="#" className="footer-link">
                  {item}
                </a>
              ))}
            </div>
          </div>
        </div>
      </footer>
    </div>
  )
}

export default LandingPage
