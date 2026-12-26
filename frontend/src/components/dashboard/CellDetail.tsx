import { useEffect, useState, useMemo, useRef } from 'react'
import {
  TrendingUp, AlertTriangle, XCircle, Thermometer, Shield, Building,
  Mountain, ChevronDown, ChevronUp, Pencil, Calculator, Database, Flame, Navigation, Warehouse, Scale, Download,
} from 'lucide-react'
import { BarChart, Bar, XAxis, YAxis, ResponsiveContainer, Cell, Tooltip, PieChart, Pie } from 'recharts'
import { useApp } from '@/hooks/useApp'
import { fetchPrediction, calculateEconomics, downloadReport, reverseGeocode } from '@/api/client'
import { formatPercent, getProfitColorHex, cn } from '@/lib/utils'
import { theme } from '@/lib/theme'
import Spinner from '@/components/ui/Spinner'
import ErrorBanner from '@/components/ui/ErrorBanner'
import EconomicsPanel from './EconomicsPanel'
import CloudKitchenEconomicsPanel from './CloudKitchenEconomicsPanel'
import WarehouseEconomicsPanel from './WarehouseEconomicsPanel'
import type {
  CloudKitchenEconomics,
  DataProvenanceSummary,
  DeliveryCatchment,
  EconomicParams,
  PredictionResult,
  RestaurantEconomics,
  SHAPDriver,
  VerticalEconomics,
  WarehouseEconomics,
} from '@/types/api'

function formatINR(value: number | null | undefined): string {
  if (value == null || !Number.isFinite(value)) return 'N/A'
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: 0,
  }).format(value)
}

function formatLakhs(value: number | null | undefined): string {
  if (value == null || !Number.isFinite(value)) return 'N/A'
  const sign = value < 0 ? '-' : ''
  const abs = Math.abs(value)
  if (abs >= 10_000_000) return `${sign}₹${(abs / 10_000_000).toFixed(2)}Cr`
  if (abs >= 100_000) return `${sign}₹${(abs / 100_000).toFixed(2)}L`
  return formatINR(value)
}

function RecommendationBadge({ rec }: { rec: string }) {
  const config = {
    open: { icon: TrendingUp, cls: 'badge-open', label: 'OPEN' },
    monitor: { icon: AlertTriangle, cls: 'badge-monitor', label: 'MONITOR' },
    skip: { icon: XCircle, cls: 'badge-skip', label: 'SKIP' },
  }
  const c = config[rec as keyof typeof config] || config.skip
  const Icon = c.icon
  return (
    <span className={c.cls}>
      <Icon className="w-3 h-3 mr-1" aria-hidden="true" />
      {c.label}
    </span>
  )
}

function ProvenanceBadge({ summary }: { summary: DataProvenanceSummary }) {
  const [expanded, setExpanded] = useState(false)
  const palette = {
    high: { color: theme.profitHigh, bg: 'rgb(52 211 153 / 0.08)', border: 'rgb(52 211 153 / 0.25)', label: 'HIGH' },
    moderate: { color: theme.profitMid, bg: 'rgb(251 191 36 / 0.08)', border: 'rgb(251 191 36 / 0.25)', label: 'MODERATE' },
    low: { color: theme.profitLow, bg: 'rgb(248 113 113 / 0.08)', border: 'rgb(248 113 113 / 0.25)', label: 'LOW' },
  }[summary.level]

  const provTagColor = (p: string) => {
    if (p === 'observed') return theme.profitHigh
    if (p === 'public_proxy') return theme.profitMid
    if (p === 'estimated') return theme.accent
    return theme.profitLow
  }

  return (
    <div className="rounded-xl p-3.5" style={{ background: palette.bg, border: `1px solid ${palette.border}` }}>
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Database className="w-3.5 h-3.5 flex-shrink-0" style={{ color: palette.color }} aria-hidden="true" />
          <span className="text-[11px] font-heading font-semibold uppercase tracking-wide" style={{ color: palette.color }}>
            Data Confidence: {palette.label}
          </span>
        </div>
        {summary.feature_breakdown && summary.feature_breakdown.length > 0 && (
          <button type="button" onClick={() => setExpanded(e => !e)} className="text-[10px] text-text-secondary hover:text-text-primary inline-flex items-center gap-0.5">
            {expanded ? 'Hide' : 'Sources'}
            {expanded ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
          </button>
        )}
      </div>

      <div className="mt-2 grid grid-cols-4 gap-1.5 text-center">
        <div className="rounded-md py-1" style={{ background: 'rgb(var(--bg) / 0.45)' }}>
          <div className="text-xs font-heading font-semibold text-text-primary tabular-nums">{summary.observed_count}</div>
          <div className="text-[9px] text-text-muted uppercase">Real</div>
        </div>
        <div className="rounded-md py-1" style={{ background: 'rgb(var(--bg) / 0.45)' }}>
          <div className="text-xs font-heading font-semibold text-text-primary tabular-nums">{summary.proxy_count}</div>
          <div className="text-[9px] text-text-muted uppercase">Proxy</div>
        </div>
        <div className="rounded-md py-1" style={{ background: 'rgb(var(--bg) / 0.45)' }}>
          <div className="text-xs font-heading font-semibold text-text-primary tabular-nums">{summary.estimated_count}</div>
          <div className="text-[9px] text-text-muted uppercase">Est.</div>
        </div>
        <div className="rounded-md py-1" style={{ background: 'rgb(var(--bg) / 0.45)' }}>
          <div className="text-xs font-heading font-semibold text-text-primary tabular-nums">{summary.synthetic_count}</div>
          <div className="text-[9px] text-text-muted uppercase">Synth.</div>
        </div>
      </div>

      <p className="mt-2 text-[10px] leading-relaxed text-text-secondary">{summary.disclosure}</p>

      {expanded && summary.feature_breakdown.length > 0 && (
        <div className="mt-2.5 pt-2 space-y-1 max-h-40 overflow-y-auto" style={{ borderTop: '1px solid rgb(var(--line) / 0.08)' }}>
          {summary.feature_breakdown.map(f => (
            <div key={f.name} className="flex items-center justify-between gap-2 text-[10px]">
              <span className="text-text-secondary truncate" title={f.source}>{f.name}</span>
              <span className="uppercase font-heading flex-shrink-0" style={{ color: provTagColor(f.provenance) }}>
                {f.provenance.replace('_', ' ')}
              </span>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

function DeliveryCatchmentCard({ catchment }: { catchment: DeliveryCatchment }) {
  const isOsrm = catchment.method === 'osrm_network'
  return (
    <div className="glass-card p-4">
      <div className="flex items-center justify-between mb-2.5">
        <div className="flex items-center gap-2">
          <Navigation className="w-3.5 h-3.5" style={{ color: '#fb923c' }} aria-hidden="true" />
          <span className="metric-label">Delivery catchment</span>
        </div>
        <span className="text-[9px] font-heading uppercase px-1.5 py-0.5 rounded" style={{ color: isOsrm ? theme.profitHigh : theme.profitMid, background: isOsrm ? 'rgb(52 211 153 / 0.1)' : 'rgb(251 191 36 / 0.1)' }}>
          {isOsrm ? 'OSRM Live' : 'Est. Proxy'}
        </span>
      </div>
      <div className="grid grid-cols-2 gap-2 text-center">
        <div className="rounded-lg p-2" style={{ background: 'rgb(var(--surface-raised) / 0.4)' }}>
          <div className="text-[10px] text-text-muted uppercase">15 min reach</div>
          <div className="text-sm font-heading font-semibold text-text-primary tabular-nums">{catchment.radius_15min_km} km</div>
          <div className="text-[9px] text-text-subtle tabular-nums">~{catchment.reachable_pop_15min.toLocaleString()} pop</div>
        </div>
        <div className="rounded-lg p-2" style={{ background: 'rgb(var(--surface-raised) / 0.4)' }}>
          <div className="text-[10px] text-text-muted uppercase">30 min reach</div>
          <div className="text-sm font-heading font-semibold text-text-primary tabular-nums">{catchment.radius_30min_km} km</div>
          <div className="text-[9px] text-text-subtle tabular-nums">~{catchment.reachable_pop_30min.toLocaleString()} pop</div>
        </div>
      </div>
      <div className="mt-2 flex justify-between text-[10px] text-text-muted">
        <span>Est. speed: <strong className="text-text-secondary">{catchment.effective_speed_kmh} km/h</strong></span>
        <span>Congestion: <strong className="text-text-secondary">{Math.round(catchment.congestion_index * 100)}%</strong></span>
      </div>
    </div>
  )
}

function ShapChart({ drivers }: { drivers: SHAPDriver[] }) {
  if (!drivers || drivers.length === 0) return null
  const data = drivers.map(d => ({
    name: d.feature.replace(/_/g, ' '),
    value: d.impact,
    fill: d.impact > 0 ? theme.profitHigh : theme.profitLow,
  }))
  return (
    <div className="h-40">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} layout="vertical" margin={{ left: 10, right: 10, top: 5, bottom: 5 }}>
          <XAxis type="number" tick={{ fill: theme.textSubtle, fontSize: 10 }} axisLine={false} tickLine={false} />
          <YAxis type="category" dataKey="name" tick={{ fill: theme.textMuted, fontSize: 11 }} axisLine={false} tickLine={false} width={130} />
          <Tooltip contentStyle={{ background: theme.surface, border: '1px solid rgb(var(--line) / 0.08)', borderRadius: '10px', color: theme.text, fontSize: '12px' }} formatter={(val: unknown) => [Number(val).toFixed(4), 'Impact']} />
          <Bar dataKey="value" radius={[0, 4, 4, 0]} barSize={14}>
            {data.map((entry, index) => <Cell key={index} fill={entry.fill} />)}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}

const WH_PIE_COLORS = ['#7aa2ff', '#fb923c', '#34d399', '#fbbf24', '#a78bfa']

function WarehouseEconomicsCard({
  economics,
  sourceLabel,
  isSolverOutput,
  assignedZones,
  avgOutboundKm,
  onApply,
  onReset,
  applying,
}: {
  economics: WarehouseEconomics
  sourceLabel: string
  isSolverOutput: boolean
  assignedZones?: number | null
  avgOutboundKm?: number | null
  onApply: (params: EconomicParams) => void
  onReset: () => void
  applying: boolean
}) {
  const [editing, setEditing] = useState(false)
  const pieData = economics.cost_breakdown.filter(b => b.amount > 0)

  return (
    <div className="glass-card p-5">
      <div className="flex items-center justify-between gap-2 mb-2">
        <div className="flex items-center gap-2">
          <Warehouse className="w-4 h-4 text-accent" aria-hidden="true" />
          <span className="metric-label">Total logistics cost</span>
        </div>
        <button type="button" onClick={() => setEditing(e => !e)} className="inline-flex items-center gap-1 text-[10px] font-heading text-accent hover:underline">
          <Pencil className="w-3 h-3" aria-hidden="true" />
          {editing ? 'Close' : 'Edit assumptions'}
        </button>
      </div>

      {/* Explicit single-source-of-truth badge: solver allocation vs standalone baseline */}
      <div className="flex items-center justify-between gap-2 mb-2.5">
        <span className="text-[10px] text-text-muted truncate">{economics.warehouse_type_label}</span>
        <span
          className="text-[9px] font-heading uppercase tracking-wide px-1.5 py-0.5 rounded flex-shrink-0"
          style={{
            color: isSolverOutput ? theme.accent : theme.profitMid,
            background: isSolverOutput ? 'rgb(122 162 255 / 0.14)' : 'rgb(251 191 36 / 0.1)',
            border: isSolverOutput ? '1px solid rgb(122 162 255 / 0.3)' : '1px solid rgb(251 191 36 / 0.25)',
          }}
        >
          {sourceLabel}
        </span>
      </div>

      <div className="grid grid-cols-2 gap-2.5">
        <div className="rounded-lg p-2.5" style={{ background: 'rgb(var(--surface-raised) / 0.4)' }}>
          <div className="text-[10px] text-text-muted uppercase">Total cost / mo</div>
          <div className="text-sm font-heading font-semibold text-accent tabular-nums mt-0.5">{formatLakhs(economics.total_monthly_cost)}</div>
          <div className="text-[9px] text-text-subtle tabular-nums">
            {assignedZones != null
              ? [
                  `${assignedZones} zones`,
                  avgOutboundKm != null && Number.isFinite(avgOutboundKm)
                    ? `${avgOutboundKm.toFixed(1)} km avg`
                    : null,
                ].filter(Boolean).join(' · ')
              : economics.is_within_facility_budget ? 'Within budget' : 'Over budget'}
          </div>
        </div>
        <div className="rounded-lg p-2.5" style={{ background: 'rgb(var(--surface-raised) / 0.4)' }}>
          <div className="text-[10px] text-text-muted uppercase">Cost / delivery</div>
          <div className="text-sm font-heading font-semibold text-text-primary tabular-nums mt-0.5">
            {economics.cost_per_delivery != null ? `₹${economics.cost_per_delivery.toFixed(2)}` : 'N/A'}
          </div>
          <div className="text-[9px] text-text-subtle tabular-nums">{economics.capacity_utilization_pct.toFixed(1)}% capacity</div>
        </div>
      </div>

      {pieData.length > 0 && (
        <div className="mt-3 h-32">
          <ResponsiveContainer width="100%" height="100%">
            <PieChart>
              <Pie data={pieData} dataKey="amount" nameKey="category" innerRadius={28} outerRadius={48} paddingAngle={2}>
                {pieData.map((_, idx) => <Cell key={idx} fill={WH_PIE_COLORS[idx % WH_PIE_COLORS.length]} />)}
              </Pie>
              <Tooltip contentStyle={{ background: theme.surface, border: '1px solid rgb(var(--line) / 0.08)', borderRadius: '10px', color: theme.text, fontSize: '11px' }} formatter={(v: unknown) => [formatLakhs(Number(v)), 'Monthly']} />
            </PieChart>
          </ResponsiveContainer>
        </div>
      )}

      <div className="mt-2 pt-2 space-y-1 text-[10px]" style={{ borderTop: '1px solid rgb(var(--line) / 0.08)' }}>
        {economics.cost_breakdown.map((item, idx) => (
          <div key={item.category} className="flex items-center justify-between text-text-secondary">
            <span className="flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-full" style={{ background: WH_PIE_COLORS[idx % WH_PIE_COLORS.length] }} />
              {item.category}
            </span>
            <span className="font-heading tabular-nums text-text-primary">{formatLakhs(item.amount)}/mo</span>
          </div>
        ))}
      </div>

      <p className="mt-2.5 text-[10px] text-text-subtle leading-relaxed">{economics.disclaimer}</p>

      {editing && (
        <WarehouseEconomicsPanel
          initialAssumptions={economics.assumptions_used}
          applying={applying}
          onApply={params => { onApply(params); setEditing(false) }}
          onReset={() => { onReset(); setEditing(false) }}
        />
      )}
    </div>
  )
}

function RestaurantEconomicsCard({ economics, onApply, onReset, applying }: { economics: RestaurantEconomics; onApply: (params: EconomicParams) => void; onReset: () => void; applying: boolean }) {
  const [editing, setEditing] = useState(false)
  const profitPositive = economics.monthly_operating_profit > 0
  return (
    <div className="glass-card p-5">
      <div className="flex items-center justify-between gap-2 mb-3">
        <div className="flex items-center gap-2">
          <Calculator className="w-4 h-4 text-accent" aria-hidden="true" />
          <span className="metric-label">Financial projections</span>
        </div>
        <button type="button" onClick={() => setEditing(e => !e)} className="inline-flex items-center gap-1 text-[10px] font-heading text-accent hover:underline">
          <Pencil className="w-3 h-3" aria-hidden="true" />
          {editing ? 'Close' : 'Edit assumptions'}
        </button>
      </div>
      <div className="grid grid-cols-2 gap-2.5">
        <div className="rounded-lg p-2.5" style={{ background: 'rgb(var(--surface-raised) / 0.4)' }}>
          <div className="text-[10px] text-text-muted uppercase">Monthly revenue</div>
          <div className="text-sm font-heading font-semibold text-text-primary tabular-nums mt-0.5">{formatLakhs(economics.projected_monthly_revenue)}</div>
          <div className="text-[9px] text-text-subtle tabular-nums">{economics.monthly_covers.toLocaleString()} covers @ {formatINR(economics.avg_bill_value)}</div>
        </div>
        <div className="rounded-lg p-2.5" style={{ background: 'rgb(var(--surface-raised) / 0.4)' }}>
          <div className="text-[10px] text-text-muted uppercase">Operating profit</div>
          <div className="text-sm font-heading font-semibold tabular-nums mt-0.5" style={{ color: profitPositive ? theme.profitHigh : theme.profitLow }}>{formatLakhs(economics.monthly_operating_profit)}</div>
          <div className="text-[9px] text-text-subtle tabular-nums">CM {(economics.contribution_margin_ratio * 100).toFixed(1)}%</div>
        </div>
        <div className="rounded-lg p-2.5" style={{ background: 'rgb(var(--surface-raised) / 0.4)' }}>
          <div className="text-[10px] text-text-muted uppercase">Break-even rev.</div>
          <div className="text-sm font-heading font-semibold text-text-primary tabular-nums mt-0.5">{formatLakhs(economics.break_even_revenue)}</div>
          <div className="text-[9px] text-text-subtle tabular-nums">{economics.break_even_covers_per_day != null ? `${economics.break_even_covers_per_day.toFixed(0)} covers/day` : 'No break-even (CM ≤ 0)'}</div>
        </div>
        <div className="rounded-lg p-2.5" style={{ background: 'rgb(var(--surface-raised) / 0.4)' }}>
          <div className="text-[10px] text-text-muted uppercase">Payback period</div>
          <div className="text-sm font-heading font-semibold tabular-nums mt-0.5" style={{ color: economics.payback_months != null ? theme.text : theme.profitLow }}>{economics.payback_months != null ? `${economics.payback_months} mo` : 'N/A'}</div>
          <div className="text-[9px] text-text-subtle tabular-nums">{economics.payback_months != null ? `Incl. deposit: ${economics.cash_payback_months ?? 'N/A'} mo` : 'Negative cash flow'}</div>
        </div>
      </div>
      <p className="mt-2.5 text-[10px] text-text-subtle leading-relaxed">{economics.disclaimer}</p>
      {editing && <EconomicsPanel initialAssumptions={economics.assumptions_used} applying={applying} onApply={params => { onApply(params); setEditing(false) }} onReset={() => { onReset(); setEditing(false) }} />}
    </div>
  )
}

function CloudKitchenEconomicsCard({ economics, onApply, onReset, applying }: { economics: CloudKitchenEconomics; onApply: (params: EconomicParams) => void; onReset: () => void; applying: boolean }) {
  const [editing, setEditing] = useState(false)
  const profitPositive = economics.monthly_operating_profit > 0
  return (
    <div className="glass-card p-5">
      <div className="flex items-center justify-between gap-2 mb-3">
        <div className="flex items-center gap-2">
          <Flame className="w-4 h-4" style={{ color: '#fb923c' }} aria-hidden="true" />
          <span className="metric-label">Kitchen unit economics</span>
        </div>
        <button type="button" onClick={() => setEditing(e => !e)} className="inline-flex items-center gap-1 text-[10px] font-heading text-accent hover:underline">
          <Pencil className="w-3 h-3" aria-hidden="true" />
          {editing ? 'Close' : 'Edit assumptions'}
        </button>
      </div>
      <div className="grid grid-cols-2 gap-2.5">
        <div className="rounded-lg p-2.5" style={{ background: 'rgb(var(--surface-raised) / 0.4)' }}>
          <div className="text-[10px] text-text-muted uppercase">Contrib. / order</div>
          <div className="text-sm font-heading font-semibold tabular-nums mt-0.5" style={{ color: economics.contribution_per_order > 0 ? theme.profitHigh : theme.profitLow }}>{formatINR(economics.contribution_per_order)}</div>
          <div className="text-[9px] text-text-subtle tabular-nums">of {formatINR(economics.avg_order_value)} AOV</div>
        </div>
        <div className="rounded-lg p-2.5" style={{ background: 'rgb(var(--surface-raised) / 0.4)' }}>
          <div className="text-[10px] text-text-muted uppercase">Operating profit</div>
          <div className="text-sm font-heading font-semibold tabular-nums mt-0.5" style={{ color: profitPositive ? theme.profitHigh : theme.profitLow }}>{formatLakhs(economics.monthly_operating_profit)}</div>
          <div className="text-[9px] text-text-subtle tabular-nums">{economics.expected_orders_per_day} orders/day</div>
        </div>
        <div className="rounded-lg p-2.5" style={{ background: 'rgb(var(--surface-raised) / 0.4)' }}>
          <div className="text-[10px] text-text-muted uppercase">Break-even orders</div>
          <div className="text-sm font-heading font-semibold text-text-primary tabular-nums mt-0.5">{economics.breakeven_orders_per_day != null ? `${economics.breakeven_orders_per_day}/day` : 'N/A'}</div>
          <div className="text-[9px] text-text-subtle tabular-nums">Target: {economics.target_profit_orders_per_day != null ? `${economics.target_profit_orders_per_day}/day` : 'N/A'}</div>
        </div>
        <div className="rounded-lg p-2.5" style={{ background: 'rgb(var(--surface-raised) / 0.4)' }}>
          <div className="text-[10px] text-text-muted uppercase">Payback period</div>
          <div className="text-sm font-heading font-semibold tabular-nums mt-0.5" style={{ color: economics.payback_months != null ? theme.text : theme.profitLow }}>{economics.payback_months != null ? `${economics.payback_months} mo` : 'N/A'}</div>
          <div className="text-[9px] text-text-subtle tabular-nums">Cap. util: {economics.capacity_utilization_pct}%</div>
        </div>
      </div>
      <div className="mt-3 pt-3 space-y-1 text-[10px]" style={{ borderTop: '1px solid rgb(var(--line) / 0.08)' }}>
        <div className="flex justify-between text-text-secondary"><span>AOV</span><span className="font-heading tabular-nums text-text-primary">{formatINR(economics.avg_order_value)}</span></div>
        <div className="flex justify-between text-text-muted"><span>− Food cost</span><span className="font-heading tabular-nums">{formatINR(economics.food_cost_per_order)}</span></div>
        <div className="flex justify-between text-text-muted"><span>− Packaging</span><span className="font-heading tabular-nums">{formatINR(economics.packaging_cost_per_order)}</span></div>
        <div className="flex justify-between text-text-muted"><span>− Platform fee</span><span className="font-heading tabular-nums">{formatINR(economics.platform_fee_per_order)}</span></div>
        <div className="flex justify-between text-text-muted"><span>− Delivery borne</span><span className="font-heading tabular-nums">{formatINR(economics.delivery_cost_per_order)}</span></div>
        <div className="flex justify-between text-text-muted"><span>− Other variable</span><span className="font-heading tabular-nums">{formatINR(economics.other_variable_per_order)}</span></div>
      </div>
      <p className="mt-2.5 text-[10px] text-text-subtle leading-relaxed">{economics.disclaimer}</p>
      {editing && <CloudKitchenEconomicsPanel initialAssumptions={economics.assumptions_used} applying={applying} onApply={params => { onApply(params); setEditing(false) }} onReset={() => { onReset(); setEditing(false) }} />}
    </div>
  )
}

interface CellDetailProps {
  gridId: string
}

export default function CellDetail({ gridId }: CellDetailProps) {
  const {
    predictions, selectedCity, businessType, economicParams, setEconomicParams, resetEconomicParams,
    compareIds, toggleCompare, optimizeResult,
  } = useApp()
  const isCompared = compareIds.includes(gridId)
  const basicPred = useMemo(() => predictions.find(p => p.grid_id === gridId), [predictions, gridId])

  // Single source of truth: if this cell is an optimal warehouse in the latest FLP run,
  // bind directly to that solver allocation object rather than standalone baseline defaults.
  const activeSolverHub = useMemo(() => {
    if (businessType !== 'warehouse' || !optimizeResult) return null
    return optimizeResult.hub_details.find(h => h.grid_id === gridId) ?? null
  }, [businessType, optimizeResult, gridId])

  const [detail, setDetail] = useState<PredictionResult | null>(() => basicPred ?? null)
  const [economics, setEconomics] = useState<VerticalEconomics | null>(() => basicPred?.economics ?? null)
  const [catchment, setCatchment] = useState<DeliveryCatchment | null>(() => basicPred?.delivery_catchment ?? null)
  const [userEditedWh, setUserEditedWh] = useState(false)
  const [areaName, setAreaName] = useState<string>('')
  const [loading, setLoading] = useState(() => !!basicPred)
  const [econUpdating, setEconUpdating] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const reqId = useRef(0)

  useEffect(() => {
    if (!basicPred) return
    const id = ++reqId.current
    fetchPrediction({ lat: basicPred.lat, lon: basicPred.lon, grid_id: gridId }, selectedCity, businessType, Object.keys(economicParams).length > 0 ? economicParams : undefined)
      .then(result => {
        if (reqId.current !== id) return
        setDetail(result)
        if (result.economics) setEconomics(result.economics)
        if (result.delivery_catchment) setCatchment(result.delivery_catchment)
      })
      .catch(() => { if (reqId.current === id) setError('Could not load full details for this cell.') })
      .finally(() => { if (reqId.current === id) setLoading(false) })

    reverseGeocode(basicPred.lat, basicPred.lon)
      .then(geo => { if (reqId.current === id) setAreaName(geo.area_name) })
      .catch(() => { if (reqId.current === id) setAreaName('') })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [gridId, basicPred, selectedCity, businessType])

  const handleApplyEconomics = async (params: EconomicParams) => {
    setEconomicParams(params)
    setUserEditedWh(true)
    setEconUpdating(true)
    try {
      const resp = await calculateEconomics({ city: selectedCity, business_type: businessType, grid_id: gridId, ml_probability: detail?.p_profit, economic_params: params })
      setEconomics(resp.economics)
      if (resp.delivery_catchment) setCatchment(resp.delivery_catchment)
    } catch {
      setError('Could not recalculate economics with these assumptions.')
    } finally {
      setEconUpdating(false)
    }
  }

  const handleResetEconomics = async () => {
    resetEconomicParams()
    setUserEditedWh(false)
    setEconUpdating(true)
    try {
      const resp = await calculateEconomics({ city: selectedCity, business_type: businessType, grid_id: gridId, ml_probability: detail?.p_profit })
      setEconomics(resp.economics)
      if (resp.delivery_catchment) setCatchment(resp.delivery_catchment)
    } catch {
      // ignore
    } finally {
      setEconUpdating(false)
    }
  }

  const useSolverWh = Boolean(
    businessType === 'warehouse' &&
    activeSolverHub &&
    activeSolverHub.total_monthly_cost != null &&
    !userEditedWh
  )
  const syncedWarehouseEconomics: WarehouseEconomics | null = useMemo(() => {
    if (!useSolverWh || !activeSolverHub) return null
    const base = (economics && economics.business_type === 'warehouse' ? economics : null) as WarehouseEconomics | null
    const dDay = activeSolverHub.assigned_demand_daily ?? base?.daily_shipment_volume ?? 0
    const fac = activeSolverHub.facility_cost ?? base?.facility_cost ?? 0
    const inb = activeSolverHub.inbound_transport_cost ?? base?.inbound_transport_cost ?? 0
    const out = activeSolverHub.outbound_transport_cost ?? base?.outbound_transport_cost ?? 0
    const lab = activeSolverHub.labour_cost ?? base?.labour_cost ?? 0
    const inv = activeSolverHub.inventory_holding_cost ?? base?.inventory_holding_cost ?? 0
    const breakdown =
      activeSolverHub.cost_breakdown && activeSolverHub.cost_breakdown.length > 0
        ? activeSolverHub.cost_breakdown
        : [
            { category: 'Facility', amount: fac },
            { category: 'Inbound', amount: inb },
            { category: 'Outbound', amount: out },
            { category: 'Labour', amount: lab },
            { category: 'Inventory', amount: inv },
          ]
    return {
      business_type: 'warehouse',
      warehouse_type: activeSolverHub.warehouse_type ?? base?.warehouse_type ?? 'last_mile',
      warehouse_type_label: activeSolverHub.warehouse_type_label ?? base?.warehouse_type_label ?? 'Last-Mile Fulfilment Hub',
      monthly_rent: base?.monthly_rent ?? 0,
      facility_cost: fac,
      inbound_transport_cost: inb,
      outbound_transport_cost: out,
      labour_cost: lab,
      inventory_holding_cost: inv,
      fixed_monthly_cost: fac + lab + inv,
      total_monthly_cost: activeSolverHub.total_monthly_cost!,
      cost_per_delivery: activeSolverHub.cost_per_delivery ?? null,
      daily_shipment_volume: dDay,
      monthly_shipment_volume: dDay * 30,
      capacity_units_per_day: activeSolverHub.capacity_units_per_day ?? base?.capacity_units_per_day ?? 4500,
      capacity_utilization_pct: activeSolverHub.utilization_pct ?? 0,
      avg_outbound_distance_km: activeSolverHub.avg_outbound_distance_km ?? base?.avg_outbound_distance_km ?? 0,
      is_within_facility_budget: activeSolverHub.is_within_facility_budget ?? base?.is_within_facility_budget ?? true,
      cost_breakdown: breakdown,
      assumptions_used: {
        ...(base?.assumptions_used ?? {}),
        warehouse_type: activeSolverHub.warehouse_type ?? base?.warehouse_type ?? 'last_mile',
        daily_shipment_volume: Math.round(dDay),
        capacity_units_per_day: activeSolverHub.capacity_units_per_day ?? base?.capacity_units_per_day ?? 4500,
        outbound_avg_distance_km: activeSolverHub.avg_outbound_distance_km ?? base?.avg_outbound_distance_km ?? 0,
      },
      is_user_configured: false,
      disclaimer:
        'Synced directly with the active FLP solver allocation (unique demand assignment; zero double-counting). ' +
        'Proxy transport/land inputs — verify locally before committing.',
    }
  }, [useSolverWh, activeSolverHub, economics])

  if (!detail) return <div className="p-5 flex items-center justify-center"><Spinner /></div>

  const profitColor = getProfitColorHex(detail.p_profit)
  const isKitchen = businessType === 'cloud_kitchen'
  const isWarehouse = businessType === 'warehouse'

  const warehouseCardEconomics: WarehouseEconomics | null =
    syncedWarehouseEconomics ??
    (economics && economics.business_type === 'warehouse' ? (economics as WarehouseEconomics) : null)

  const engineLabel = isWarehouse
    ? (useSolverWh ? (activeSolverHub?.solver_used ?? optimizeResult?.model_used ?? 'FLP HiGHS') : 'Standalone baseline')
    : isKitchen
    ? 'Heuristic v1'
    : detail.is_cold_start
    ? 'Thompson'
    : 'LightGBM'

  return (
    <div>
      <div className="px-5 py-3 flex items-start justify-between gap-2 text-xs text-text-secondary">
        <div className="min-w-0">
          {areaName && <div className="truncate mb-0.5">{areaName}</div>}
          <div className="text-[10px] text-text-muted font-heading tabular-nums">{detail.lat.toFixed(5)}, {detail.lon.toFixed(5)}</div>
        </div>
        <div className="flex items-center gap-1.5 flex-shrink-0">
          <button
            type="button"
            onClick={() => toggleCompare(gridId)}
            className="inline-flex items-center gap-1 px-2 py-1 rounded-md text-[10px] font-heading transition-colors"
            style={{
              color: isCompared ? '#0b0d10' : 'rgb(var(--accent))',
              background: isCompared ? 'rgb(var(--accent))' : 'rgb(var(--accent) / 0.12)',
              border: '1px solid rgb(var(--accent) / 0.3)',
            }}
          >
            <Scale className="w-3 h-3" aria-hidden="true" />
            {isCompared ? 'Added' : 'Compare'}
          </button>
          <button
            type="button"
            onClick={() => downloadReport({
              city: selectedCity,
              business_type: businessType,
              grid_ids: [gridId],
              format: 'csv',
              economic_params: Object.keys(economicParams).length > 0 ? economicParams : undefined,
              solver_allocations: useSolverWh && activeSolverHub ? [activeSolverHub] : undefined,
              run_id: optimizeResult?.run_id ?? undefined,
            })}
            title="Export CSV report for this cell"
            aria-label="Export CSV report"
            className="p-1.5 rounded-md text-text-muted hover:text-text-primary transition-colors"
            style={{ background: 'rgb(var(--surface-raised) / 0.5)', border: '1px solid rgb(var(--line) / 0.08)' }}
          >
            <Download className="w-3 h-3" aria-hidden="true" />
          </button>
        </div>
      </div>

      <div className="px-5 pb-5 space-y-4">
        {error && <ErrorBanner message={error} />}

        <div className="glass-card p-5">
          <div className="flex items-center justify-between mb-3">
            <span className="metric-label">
              {isWarehouse ? 'Site suitability index' : isKitchen ? 'Delivery demand index' : 'Location signal score'}
            </span>
            <RecommendationBadge rec={detail.recommendation} />
          </div>
          <div className="text-4xl font-bold mb-3 font-heading tabular-nums" style={{ color: profitColor }}>{formatPercent(detail.p_profit)}</div>
          <div className="w-full h-1.5 rounded-full overflow-hidden" style={{ background: 'rgb(var(--line) / 0.08)' }}>
            <div className="h-full rounded-full transition-all duration-700 ease-out" style={{ backgroundColor: profitColor, width: `${Math.min(detail.p_profit * 100, 100)}%` }} />
          </div>
          {detail.ci_lower !== null && detail.ci_upper !== null && (
            <div className="mt-3 flex gap-4 text-xs text-text-secondary">
              <div><span className="text-text-muted">CI lower:</span> <span className="font-heading text-text-primary tabular-nums">{detail.ci_lower.toFixed(3)}</span></div>
              <div><span className="text-text-muted">CI upper:</span> <span className="font-heading text-text-primary tabular-nums">{detail.ci_upper.toFixed(3)}</span></div>
            </div>
          )}
        </div>

        {detail.data_confidence && <ProvenanceBadge summary={detail.data_confidence} />}
        {isKitchen && catchment && <DeliveryCatchmentCard catchment={catchment} />}

        {warehouseCardEconomics && isWarehouse && (
          <WarehouseEconomicsCard
            economics={warehouseCardEconomics}
            sourceLabel={useSolverWh ? 'Solver allocation' : 'Standalone baseline estimate'}
            isSolverOutput={useSolverWh}
            assignedZones={useSolverWh ? activeSolverHub?.assigned_clusters : null}
            avgOutboundKm={useSolverWh ? activeSolverHub?.avg_outbound_distance_km : null}
            applying={econUpdating}
            onApply={handleApplyEconomics}
            onReset={handleResetEconomics}
          />
        )}
        {economics && economics.business_type === 'cloud_kitchen' && (
          <CloudKitchenEconomicsCard economics={economics as CloudKitchenEconomics} applying={econUpdating} onApply={handleApplyEconomics} onReset={handleResetEconomics} />
        )}
        {economics && economics.business_type === 'restaurant' && (
          <RestaurantEconomicsCard economics={economics as RestaurantEconomics} applying={econUpdating} onApply={handleApplyEconomics} onReset={handleResetEconomics} />
        )}

        {detail.geo_context && detail.geo_context.elevation_m != null && (
          <div className="glass-card p-4 flex items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <Mountain className="w-4 h-4 text-accent flex-shrink-0" aria-hidden="true" />
              <div>
                <div className="metric-label">Terrain (SRTM 30m)</div>
                <div className="text-sm font-heading font-semibold text-text-primary tabular-nums mt-0.5">{detail.geo_context.elevation_m.toFixed(0)} m elevation</div>
              </div>
            </div>
            {detail.geo_context.flood_risk_score != null && (
              <div className="text-right">
                <div className="text-[10px] text-text-muted uppercase">Flood proxy</div>
                <div className="text-xs font-heading font-semibold tabular-nums" style={{ color: detail.geo_context.flood_risk_score > 0.7 ? theme.profitLow : detail.geo_context.flood_risk_score > 0.4 ? theme.profitMid : theme.profitHigh }}>
                  {(detail.geo_context.flood_risk_score * 100).toFixed(0)}% rel.
                </div>
              </div>
            )}
          </div>
        )}

        {!isKitchen && !isWarehouse && (
          <div className="glass-card p-5">
            <div className="flex items-center justify-between mb-3">
              <span className="metric-label">Top feature impacts (SHAP)</span>
              {loading && <Spinner className="w-3 h-3" />}
            </div>
            {detail.shap_drivers && detail.shap_drivers.length > 0 ? (
              <ShapChart drivers={detail.shap_drivers} />
            ) : detail.is_cold_start ? (
              <div className="text-xs text-text-muted py-4 text-center">No SHAP data — cold-start cells use Thompson Sampling</div>
            ) : loading ? (
              <div className="text-xs text-text-muted py-4 text-center">Loading SHAP analysis…</div>
            ) : (
              <div className="text-xs text-text-muted py-4 text-center">SHAP data unavailable</div>
            )}
          </div>
        )}

        <div className="grid grid-cols-2 gap-3">
          <div className="glass-card p-4">
            <Thermometer className="w-4 h-4 text-accent mb-2" aria-hidden="true" />
            <div className="metric-label">Engine</div>
            <div className="text-sm font-semibold text-text-primary mt-1 font-heading truncate" title={engineLabel}>
              {engineLabel}
            </div>
          </div>
          <div className="glass-card p-4">
            <Shield className="w-4 h-4 text-accent mb-2" aria-hidden="true" />
            <div className="metric-label">Interval width</div>
            <div className="text-sm font-semibold text-text-primary mt-1 font-heading tabular-nums">
              {detail.ci_lower !== null && detail.ci_upper !== null ? `±${((detail.ci_upper - detail.ci_lower) * 50).toFixed(1)}%` : 'N/A'}
            </div>
          </div>
        </div>

        <div className="glass-card p-5">
          <div className="flex items-center gap-2 mb-3">
            <Building className="w-4 h-4 text-accent" aria-hidden="true" />
            <span className="metric-label">Preliminary assessment</span>
          </div>
          <div className={cn('text-lg font-bold mb-1 font-heading', detail.p_profit > 0.7 ? 'text-accent' : detail.p_profit >= 0.4 ? 'text-warning' : 'text-danger')}>
            {detail.p_profit > 0.7 ? 'Strong signal' : detail.p_profit >= 0.4 ? 'Needs monitoring' : 'Weak signal'}
          </div>
          <p className="text-xs text-text-muted leading-relaxed">
            {isWarehouse
              ? 'Verify industrial zoning, truck turning access, power reliability, and actual lease quotes before signing.'
              : isKitchen
              ? 'Verify rider parking, exhaust/drainage infrastructure, and local aggregator demand before signing a lease.'
              : detail.p_profit > 0.7
              ? 'Strong location signal from mapped proxies. Validate local rent, footfall, and lease terms before committing.'
              : detail.p_profit >= 0.4
              ? 'Moderate potential. Test rent sensitivity in the assumptions panel above and verify competition locally.'
              : 'Low model signal. Explore alternative cells.'}
          </p>
          <div className="mt-4 pt-4 flex justify-between items-center" style={{ borderTop: '1px solid rgb(var(--line) / 0.08)' }}>
            <span className="text-xs text-text-muted font-heading tracking-wide">
              {isWarehouse ? 'TOTAL COST / MO' : 'BASELINE EST. CAPEX'}
            </span>
            <span className="font-heading font-bold text-accent tabular-nums text-lg">
              {isWarehouse && warehouseCardEconomics
                ? formatINR(warehouseCardEconomics.total_monthly_cost)
                : detail.estimated_cost != null
                ? formatINR(detail.estimated_cost)
                : 'N/A'}
            </span>
          </div>
        </div>
      </div>
    </div>
  )
}
