import { useEffect, useState } from 'react'
import { createPortal } from 'react-dom'
import { X, Download, Scale, Trash2 } from 'lucide-react'
import { useApp } from '@/hooks/useApp'
import { fetchPrediction, downloadReport } from '@/api/client'
import { formatPercent } from '@/lib/utils'
import type {
  CloudKitchenEconomics,
  PredictionResult,
  RestaurantEconomics,
  WarehouseEconomics,
} from '@/types/api'
import Button from '@/components/ui/Button'
import Spinner from '@/components/ui/Spinner'

interface ComparePanelProps {
  open: boolean
  onClose: () => void
}

function fmtL(v: number | null | undefined): string {
  if (v == null || !Number.isFinite(v)) return 'N/A'
  const sign = v < 0 ? '-' : ''
  const abs = Math.abs(v)
  if (abs >= 10_000_000) return `${sign}₹${(abs / 10_000_000).toFixed(2)}Cr`
  if (abs >= 100_000) return `${sign}₹${(abs / 100_000).toFixed(2)}L`
  return `${sign}₹${Math.round(abs).toLocaleString('en-IN')}`
}

export default function ComparePanel({ open, onClose }: ComparePanelProps) {
  const {
    compareIds, toggleCompare, clearCompare,
    predictions, selectedCity, businessType, economicParams, optimizeResult,
  } = useApp()
  const [rows, setRows] = useState<PredictionResult[]>([])
  const [loading, setLoading] = useState(false)
  const [exporting, setExporting] = useState(false)

  useEffect(() => {
    if (!open) return
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [open, onClose])

  useEffect(() => {
    if (!open || compareIds.length === 0) {
      setRows([])
      return
    }
    let active = true
    setLoading(true)
    const params = Object.keys(economicParams).length > 0 ? economicParams : undefined
    Promise.all(
      compareIds.map(async gid => {
        const basic = predictions.find(p => p.grid_id === gid)
        if (!basic) return null
        return fetchPrediction({ lat: basic.lat, lon: basic.lon, grid_id: gid }, selectedCity, businessType, params)
      })
    )
      .then(res => {
        if (active) setRows(res.filter((r): r is PredictionResult => r !== null))
      })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [open, compareIds, predictions, selectedCity, businessType, economicParams])

  if (!open) return null

  const handleExport = async (fmt: 'csv' | 'json') => {
    setExporting(true)
    try {
      const matchedAllocs = optimizeResult?.hub_details.filter(h => compareIds.includes(h.grid_id)) ?? []
      await downloadReport({
        city: selectedCity,
        business_type: businessType,
        grid_ids: compareIds,
        format: fmt,
        economic_params: Object.keys(economicParams).length > 0 ? economicParams : undefined,
        solver_allocations: matchedAllocs.length > 0 ? matchedAllocs : undefined,
        run_id: optimizeResult?.run_id ?? undefined,
      })
    } finally {
      setExporting(false)
    }
  }

  return createPortal(
    <div
      className="pointer-events-auto fixed inset-0 z-[2000] flex items-center justify-center p-4"
      style={{ background: 'rgb(0 0 0 / 0.65)', backdropFilter: 'blur(6px)' }}
      onClick={onClose}
    >
      <div
        className="pointer-events-auto panel w-full max-w-3xl max-h-[85vh] flex flex-col overflow-hidden"
        role="dialog"
        aria-modal="true"
        aria-label="Compare locations"
        onClick={e => e.stopPropagation()}
      >
        <div className="flex items-center justify-between px-5 py-3.5" style={{ borderBottom: '1px solid rgb(var(--line) / 0.08)' }}>
          <div className="flex items-center gap-2">
            <Scale className="w-4 h-4 text-accent" aria-hidden="true" />
            <h2 className="text-sm font-heading font-semibold text-text-primary">
              Side-by-side comparison ({compareIds.length}/3)
            </h2>
          </div>
          <div className="flex items-center gap-2">
            {compareIds.length > 0 && (
              <>
                <Button variant="secondary" size="sm" disabled={exporting} onClick={() => handleExport('csv')}>
                  <Download className="w-3.5 h-3.5" aria-hidden="true" /> CSV
                </Button>
                <Button variant="ghost" size="sm" disabled={exporting} onClick={() => handleExport('json')}>
                  JSON
                </Button>
                <Button variant="ghost" size="sm" onClick={clearCompare} aria-label="Clear comparison">
                  <Trash2 className="w-3.5 h-3.5" aria-hidden="true" />
                </Button>
              </>
            )}
            <button
              type="button"
              onClick={onClose}
              aria-label="Close comparison"
              className="p-1.5 rounded-lg hover:bg-[rgb(var(--surface-raised)/0.6)] transition-colors"
            >
              <X className="w-4 h-4 text-text-muted" />
            </button>
          </div>
        </div>

        <div className="p-5 overflow-y-auto flex-1">
          {loading ? (
            <div className="py-12 flex justify-center"><Spinner /></div>
          ) : rows.length === 0 ? (
            <p className="text-xs text-text-muted text-center py-8">
              Open any cell on the map and click <strong>Compare</strong> to add up to 3 locations here.
            </p>
          ) : (
            <div className="grid gap-3" style={{ gridTemplateColumns: `repeat(${rows.length}, minmax(0, 1fr))` }}>
              {rows.map(cell => {
                const e = cell.economics
                return (
                  <div key={cell.grid_id} className="glass-card p-4 space-y-2.5 text-xs">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-heading font-semibold text-text-primary truncate">{cell.grid_id}</span>
                      <button
                        type="button"
                        onClick={() => toggleCompare(cell.grid_id)}
                        aria-label={`Remove ${cell.grid_id}`}
                        className="text-text-muted hover:text-text-primary p-0.5"
                      >
                        <X className="w-3.5 h-3.5" />
                      </button>
                    </div>
                    <div className="text-[10px] text-text-muted tabular-nums">{cell.lat.toFixed(4)}, {cell.lon.toFixed(4)}</div>
                    <div className="pt-2 space-y-1.5" style={{ borderTop: '1px solid rgb(var(--line) / 0.08)' }}>
                      <div className="flex justify-between"><span className="text-text-muted">Score</span><span className="font-heading font-bold text-accent tabular-nums">{formatPercent(cell.p_profit)}</span></div>
                      <div className="flex justify-between"><span className="text-text-muted">Status</span><span className="font-heading uppercase text-text-primary">{cell.recommendation}</span></div>
                      <div className="flex justify-between"><span className="text-text-muted">Confidence</span><span className="font-heading uppercase text-text-secondary">{cell.data_confidence?.level ?? 'N/A'}</span></div>
                      {cell.geo_context?.elevation_m != null && (
                        <div className="flex justify-between"><span className="text-text-muted">Elevation</span><span className="font-heading tabular-nums text-text-primary">{cell.geo_context.elevation_m.toFixed(0)} m</span></div>
                      )}
                    </div>
                    {e && e.business_type === 'restaurant' && (() => {
                      const r = e as RestaurantEconomics
                      return (
                        <div className="pt-2 space-y-1.5" style={{ borderTop: '1px solid rgb(var(--line) / 0.08)' }}>
                          <div className="flex justify-between"><span className="text-text-muted">Revenue/mo</span><span className="font-heading tabular-nums text-text-primary">{fmtL(r.projected_monthly_revenue)}</span></div>
                          <div className="flex justify-between"><span className="text-text-muted">Profit/mo</span><span className="font-heading tabular-nums text-text-primary">{fmtL(r.monthly_operating_profit)}</span></div>
                          <div className="flex justify-between"><span className="text-text-muted">Break-even</span><span className="font-heading tabular-nums text-text-primary">{fmtL(r.break_even_revenue)}</span></div>
                          <div className="flex justify-between"><span className="text-text-muted">Payback</span><span className="font-heading tabular-nums text-text-primary">{r.payback_months != null ? `${r.payback_months} mo` : 'N/A'}</span></div>
                        </div>
                      )
                    })()}
                    {e && e.business_type === 'cloud_kitchen' && (() => {
                      const k = e as CloudKitchenEconomics
                      return (
                        <div className="pt-2 space-y-1.5" style={{ borderTop: '1px solid rgb(var(--line) / 0.08)' }}>
                          <div className="flex justify-between"><span className="text-text-muted">Orders/day</span><span className="font-heading tabular-nums text-text-primary">{k.expected_orders_per_day}</span></div>
                          <div className="flex justify-between"><span className="text-text-muted">Contrib./order</span><span className="font-heading tabular-nums text-text-primary">₹{k.contribution_per_order}</span></div>
                          <div className="flex justify-between"><span className="text-text-muted">Profit/mo</span><span className="font-heading tabular-nums text-text-primary">{fmtL(k.monthly_operating_profit)}</span></div>
                          <div className="flex justify-between"><span className="text-text-muted">BE orders/day</span><span className="font-heading tabular-nums text-text-primary">{k.breakeven_orders_per_day ?? 'N/A'}</span></div>
                        </div>
                      )
                    })()}
                    {e && e.business_type === 'warehouse' && (() => {
                      const w = e as WarehouseEconomics
                      const alloc = optimizeResult?.hub_details.find(h => h.grid_id === cell.grid_id)
                      const isAlloc = Boolean(alloc && alloc.total_monthly_cost != null)
                      const totCost = isAlloc ? alloc!.total_monthly_cost! : w.total_monthly_cost
                      const cpd = isAlloc ? alloc!.cost_per_delivery : w.cost_per_delivery
                      const fac = isAlloc ? (alloc!.facility_cost ?? w.facility_cost) : w.facility_cost
                      const out = isAlloc ? (alloc!.outbound_transport_cost ?? w.outbound_transport_cost) : w.outbound_transport_cost
                      return (
                        <div className="pt-2 space-y-1.5" style={{ borderTop: '1px solid rgb(var(--line) / 0.08)' }}>
                          <div className="text-[9px] font-heading uppercase tracking-wider text-text-subtle">
                            {isAlloc ? 'Solver allocation' : 'Baseline estimate'}
                          </div>
                          <div className="flex justify-between"><span className="text-text-muted">Total cost/mo</span><span className="font-heading tabular-nums text-accent">{fmtL(totCost)}</span></div>
                          <div className="flex justify-between"><span className="text-text-muted">Cost/delivery</span><span className="font-heading tabular-nums text-text-primary">{cpd != null ? `₹${cpd}` : 'N/A'}</span></div>
                          <div className="flex justify-between"><span className="text-text-muted">Facility</span><span className="font-heading tabular-nums text-text-primary">{fmtL(fac)}</span></div>
                          <div className="flex justify-between"><span className="text-text-muted">Outbound</span><span className="font-heading tabular-nums text-text-primary">{fmtL(out)}</span></div>
                        </div>
                      )
                    })()}
                  </div>
                )
              })}
            </div>
          )}
        </div>
      </div>
    </div>,
    document.body
  )
}
