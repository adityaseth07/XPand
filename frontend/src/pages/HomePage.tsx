import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ArrowRight, Utensils, Flame, Warehouse, CheckCircle2, Clock } from 'lucide-react'
import { useApp } from '@/hooks/useApp'
import type { BusinessType } from '@/types/api'
import HeroMapPreview from '@/components/landing/HeroMapPreview'
import { GridScaleVisual, PipelineVisual, ShapVisual } from '@/components/landing/FeatureVisuals'

interface VerticalCardDef {
  key: BusinessType
  title: string
  tagline: string
  metricHighlight: string
  status: 'active' | 'planned'
  statusLabel: string
  accent: string
  icon: typeof Utensils
}

const VERTICAL_CARDS: VerticalCardDef[] = [
  {
    key: 'restaurant',
    title: 'Restaurants & Cafes',
    tagline: 'Walk-in, dine-in & delivery location scoring with editable P&L and break-even analysis.',
    metricHighlight: 'Break-even revenue · Payback · Provenance',
    status: 'active',
    statusLabel: 'Phase 1 Live',
    accent: '#34d399',
    icon: Utensils,
  },
  {
    key: 'cloud_kitchen',
    title: 'Cloud Kitchens',
    tagline: 'Delivery-only catchments with travel times, order contribution & break-even orders/day.',
    metricHighlight: '15/30 min reach · Contribution/order · Overlap BIP',
    status: 'active',
    statusLabel: 'Milestone 2 Live',
    accent: '#fb923c',
    icon: Flame,
  },
  {
    key: 'warehouse',
    title: 'Warehouses & Hubs',
    tagline: 'Facility location-allocation minimizing total network logistics cost under coverage constraints.',
    metricHighlight: 'Total logistics cost · Unique-demand FLP',
    status: 'active',
    statusLabel: 'Milestone 3 Live',
    accent: '#7aa2ff',
    icon: Warehouse,
  },
]

/* ─── Feature block: a heading + description with a fragment of the product beside/below it ─── */
function FeatureBlock({
  title,
  description,
  className = '',
  split = false,
  children,
}: {
  title: string
  description: string
  className?: string
  split?: boolean
  children: React.ReactNode
}) {
  return (
    <div className={`glass-card p-6 sm:p-8 ${split ? 'md:grid md:grid-cols-2 md:gap-10 md:items-center' : ''} ${className}`}>
      <div>
        <h3 className="text-lg font-semibold text-text-primary mb-2 font-heading">{title}</h3>
        <p className="text-sm text-text-secondary leading-relaxed max-w-md">{description}</p>
      </div>
      <div className={split ? 'mt-6 md:mt-0' : ''}>{children}</div>
    </div>
  )
}

function Stat({ value, label }: { value: string; label: string }) {
  return (
    <div className="px-4 first:pl-0 last:pr-0">
      <div className="text-2xl font-semibold text-text-primary font-heading tabular-nums">{value}</div>
      <div className="text-xs text-text-muted mt-0.5">{label}</div>
    </div>
  )
}

/* ─── HOME PAGE ─── */
export default function HomePage() {
  const navigate = useNavigate()
  const { cities, setBusinessType } = useApp()
  const cityCount = cities.length || 16
  const [selectedVertical, setSelectedVertical] = useState<BusinessType>('restaurant')

  const activeCard = VERTICAL_CARDS.find(c => c.key === selectedVertical) ?? VERTICAL_CARDS[0]
  const canLaunch = activeCard.status === 'active'

  const handleLaunch = () => {
    const targetType: BusinessType = canLaunch ? selectedVertical : 'restaurant'
    setBusinessType(targetType)
    navigate(`/dashboard?type=${targetType}`)
  }

  return (
    <div className="min-h-screen relative overflow-x-hidden">
      {/* ═══ NAVBAR ═══ */}
      <nav
        className="fixed top-0 left-0 right-0 z-50 h-16 flex items-center justify-between px-4 sm:px-8"
        style={{
          background: 'rgb(var(--bg) / 0.8)',
          backdropFilter: 'blur(20px)',
          WebkitBackdropFilter: 'blur(20px)',
          borderBottom: '1px solid rgb(var(--line) / 0.06)',
        }}
      >
        <div className="flex items-center gap-2">
          <div className="live-dot-sm" />
          <span className="font-heading text-lg font-bold tracking-tight text-text-primary">X-PAND.AI</span>
        </div>

        <button onClick={handleLaunch} className="btn-nav text-sm">
          Launch dashboard <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
        </button>
      </nav>

      {/* ═══ HERO ═══ */}
      <section className="min-h-screen flex items-center pt-24 pb-16 lg:pt-20 lg:pb-12">
        <div className="max-w-7xl mx-auto px-4 sm:px-8 w-full flex flex-col lg:flex-row items-center gap-12">

          <div className="flex-1 w-full lg:max-w-[58%]">
            <h1 className="text-[42px] sm:text-[56px] lg:text-[62px] font-bold font-heading leading-[1.05] tracking-[-0.03em] mb-5 animate-fade-up" style={{ animationDelay: '0.1s' }}>
              <span className="text-text-primary">Predict where</span>
              <br />
              <span className="text-accent">profit lives.</span>
            </h1>

            <p className="text-base sm:text-lg text-text-secondary font-normal mb-6 animate-fade-up leading-relaxed max-w-lg" style={{ animationDelay: '0.2s' }}>
              Multi-vertical 500-metre grid intelligence across {cityCount} Indian cities — separating
              transparent data provenance, ML demand signals, and your own business economics.
            </p>

            {/* ═══ BUSINESS TYPE SELECTOR ═══ */}
            <div className="mb-7 animate-fade-up" style={{ animationDelay: '0.22s' }}>
              <div className="text-xs font-heading uppercase tracking-wider text-text-muted mb-3">
                What are you looking to open?
              </div>
              <div className="grid sm:grid-cols-3 gap-3" role="radiogroup" aria-label="Business type">
                {VERTICAL_CARDS.map(card => {
                  const Icon = card.icon
                  const isSelected = selectedVertical === card.key
                  return (
                    <button
                      key={card.key}
                      type="button"
                      role="radio"
                      aria-checked={isSelected}
                      onClick={() => setSelectedVertical(card.key)}
                      className="text-left rounded-xl p-3.5 transition-all duration-200 focus:outline-none focus:ring-2 focus:ring-accent"
                      style={{
                        background: isSelected
                          ? `color-mix(in srgb, ${card.accent} 10%, rgb(var(--surface)))`
                          : 'rgb(var(--surface) / 0.7)',
                        border: isSelected
                          ? `1px solid color-mix(in srgb, ${card.accent} 55%, transparent)`
                          : '1px solid rgb(var(--line) / 0.08)',
                      }}
                    >
                      <div className="flex items-center justify-between mb-2">
                        <span
                          className="w-8 h-8 rounded-lg flex items-center justify-center"
                          style={{ background: `color-mix(in srgb, ${card.accent} 14%, transparent)` }}
                        >
                          <Icon className="w-4 h-4" style={{ color: card.accent }} aria-hidden="true" />
                        </span>
                        <span
                          className="inline-flex items-center gap-1 text-[10px] font-heading px-2 py-0.5 rounded-full"
                          style={{
                            color: card.status === 'active' ? card.accent : 'rgb(var(--text-muted))',
                            background: card.status === 'active'
                              ? `color-mix(in srgb, ${card.accent} 14%, transparent)`
                              : 'rgb(var(--line) / 0.06)',
                          }}
                        >
                          {card.status === 'active'
                            ? <CheckCircle2 className="w-2.5 h-2.5" aria-hidden="true" />
                            : <Clock className="w-2.5 h-2.5" aria-hidden="true" />}
                          {card.statusLabel}
                        </span>
                      </div>
                      <div className="text-sm font-heading font-semibold text-text-primary leading-tight">
                        {card.title}
                      </div>
                      <div className="text-[11px] text-text-muted mt-1 leading-snug">
                        {card.tagline}
                      </div>
                    </button>
                  )
                })}
              </div>
              {!canLaunch && (
                <p className="text-xs text-text-muted mt-2.5">
                  <strong className="text-text-secondary">{activeCard.title}</strong> ({activeCard.statusLabel}) will add: {activeCard.metricHighlight}. Launch now to explore <strong className="text-text-secondary">Restaurants &amp; Cafes</strong>.
                </p>
              )}
            </div>

            <div className="flex flex-wrap items-center gap-y-4 mb-8 animate-fade-up" style={{ animationDelay: '0.26s' }}>
              <Stat value={String(cityCount)} label="mapped cities" />
              <div className="w-px h-10 bg-[rgb(var(--line)/0.08)]" />
              <Stat value="500m" label="grid precision" />
              <div className="w-px h-10 bg-[rgb(var(--line)/0.08)]" />
              <Stat value="3" label="business verticals" />
              <div className="w-px h-10 bg-[rgb(var(--line)/0.08)]" />
              <Stat value="SHAP" label="+ provenance" />
            </div>

            <div className="flex items-center gap-5 animate-fade-up" style={{ animationDelay: '0.3s' }}>
              <button onClick={handleLaunch} className="btn-primary group">
                {canLaunch ? `Explore ${activeCard.title}` : 'Launch Restaurants (Phase 1)'}
                <ArrowRight className="w-5 h-5 group-hover:translate-x-0.5 transition-transform" aria-hidden="true" />
              </button>
            </div>
          </div>

          <div className="flex-1 w-full flex justify-center lg:justify-end">
            <HeroMapPreview />
          </div>
        </div>
      </section>

      {/* ═══ HOW IT WORKS — each block shows a fragment of the product, not an icon ═══ */}
      <section className="py-24 px-4 sm:px-8">
        <div className="max-w-7xl mx-auto grid lg:grid-cols-5 gap-6">
          <FeatureBlock
            className="lg:col-span-3"
            title="Scored per 500-metre cell, not per pin code"
            description="Every cell of a city is scored on its own, with explicit data-provenance badges separating real WorldPop/OSM/SRTM inputs from proxies and synthetic demo labels."
          >
            <GridScaleVisual />
          </FeatureBlock>

          <FeatureBlock
            className="lg:col-span-2"
            title="Models separated from economics"
            description="ML estimates location signals; editable economics engines convert those into revenue, contribution margin, break-even and payback using your own assumptions."
          >
            <PipelineVisual />
          </FeatureBlock>

          <FeatureBlock
            className="lg:col-span-5"
            split
            title="Every score comes with its reasons & honesty"
            description="Each prediction ships with SHAP feature drivers, a confidence interval, a provenance breakdown, and a plain-language disclaimer when trained on synthetic labels."
          >
            <ShapVisual />
          </FeatureBlock>
        </div>
      </section>

      {/* ═══ FOOTER ═══ */}
      <footer className="py-8 px-4 sm:px-8 text-center" style={{ borderTop: '1px solid rgb(var(--line) / 0.06)' }}>
        <p className="text-[13px] text-text-muted">
          Built with WorldPop · OpenStreetMap · SRTM 30m · VIIRS 2024 · LightGBM · PuLP · FastAPI
        </p>
      </footer>
    </div>
  )
}
