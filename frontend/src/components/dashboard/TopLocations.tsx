import { MapPin, ChevronRight, Trophy } from 'lucide-react'
import { useApp } from '@/hooks/useApp'
import { useMapFocus } from '@/hooks/useMapFocus'
import { formatPercent, getProfitColorHex } from '@/lib/utils'
import { SkeletonRows } from '@/components/ui/Skeleton'
import EmptyState from '@/components/ui/EmptyState'
import ErrorBanner from '@/components/ui/ErrorBanner'

/**
 * List only — the GET /top fetch lives in DashboardPage so that
 * Radix Tabs doesn't wipe this component's effect on tab switch.
 */
export default function TopLocations() {
  const { topLocations, topLoading, topError, loadTopLocations, selectedCity, predictionsError } = useApp()
  const { focusCell } = useMapFocus()

  if (topLoading && topLocations.length === 0) {
    return <div className="p-4"><SkeletonRows count={4} /></div>
  }

  if (topError) {
    return (
      <div className="p-4">
        <ErrorBanner
          message={topError}
          hint="Confirm the FastAPI backend is reachable on port 8000 (or check server logs if it returned HTTP 500)."
          onRetry={() => loadTopLocations(selectedCity, 8)}
        />
      </div>
    )
  }

  if (topLocations.length === 0) {
    if (predictionsError) {
      return (
        <EmptyState
          icon={Trophy}
          title="Backend unavailable"
          hint="Resolve the API error banner above, then retry to load ranked locations."
        />
      )
    }
    return <EmptyState icon={Trophy} title="No locations yet" hint="Load a city to see its top-scoring cells." />
  }

  const hasTiedCeiling = topLocations.some(loc => loc.is_saturated_tie)

  return (
    <div className="space-y-1 p-2">
      {hasTiedCeiling && (
        <div
          className="mx-1 mb-1.5 rounded-lg px-2.5 py-1.5 text-[10px] leading-snug text-text-muted"
          style={{ background: 'rgb(var(--surface-raised) / 0.4)', border: '1px solid rgb(var(--line) / 0.06)' }}
        >
          Multiple cells hit the model’s 99.5% calibration ceiling; ties are ordered by secondary demand features.
        </div>
      )}
      {topLocations.map((loc) => (
        <button
          key={loc.grid_id}
          onClick={() => focusCell(loc.grid_id)}
          className="w-full flex items-center justify-between p-2.5 rounded-xl hover:bg-[rgb(var(--surface-raised)/0.5)] transition-colors group text-left"
        >
          <div className="flex items-center gap-3 min-w-0">
            <div
              className="w-6 h-6 rounded-lg flex items-center justify-center text-xs font-bold text-accent font-heading flex-shrink-0"
              style={{ background: 'rgb(var(--accent) / 0.1)', border: '1px solid rgb(var(--accent) / 0.2)' }}
            >
              {loc.rank}
            </div>
            <div className="min-w-0">
              <div className="text-xs font-heading font-medium text-text-primary group-hover:text-accent transition-colors truncate">
                {loc.grid_id}
              </div>
              <div className="text-[10px] text-text-muted flex items-center gap-1">
                <MapPin className="w-2.5 h-2.5 flex-shrink-0" aria-hidden="true" />
                {loc.lat.toFixed(4)}, {loc.lon.toFixed(4)}
              </div>
            </div>
          </div>
          <div className="flex items-center gap-2 flex-shrink-0">
            <div className="text-right">
              <span className="text-sm font-bold font-heading tabular-nums block leading-tight" style={{ color: getProfitColorHex(loc.p_profit) }}>
                {formatPercent(loc.p_profit)}
              </span>
              {loc.is_saturated_tie && (
                <span
                  className="mt-0.5 inline-block px-1.5 py-0.5 rounded text-[8px] font-heading uppercase tracking-wider text-text-muted"
                  style={{ background: 'rgb(var(--surface-raised) / 0.65)', border: '1px solid rgb(var(--line) / 0.08)' }}
                >
                  tied
                </span>
              )}
            </div>
            <ChevronRight className="w-3.5 h-3.5 text-text-muted opacity-0 group-hover:opacity-100 transition-opacity" aria-hidden="true" />
          </div>
        </button>
      ))}
    </div>
  )
}
