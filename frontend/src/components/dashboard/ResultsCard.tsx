import { CheckCircle2, XCircle, ListChecks, Clock } from 'lucide-react'
import { useApp } from '@/hooks/useApp'
import Panel from '@/components/ui/Panel'
import { Tabs, TabsList, TabsTrigger, TabsContent } from '@/components/ui/Tabs'
import MetricChips from './MetricChips'
import TopLocations from './TopLocations'
import OptimizerPanel from './OptimizerPanel'

function formatLakhsShort(v: number): string {
  const sign = v < 0 ? '-' : ''
  const abs = Math.abs(v)
  if (abs >= 10_000_000) return `${sign}₹${(abs / 10_000_000).toFixed(2)}Cr`
  if (abs >= 100_000) return `${sign}₹${(abs / 100_000).toFixed(1)}L`
  return `${sign}₹${Math.round(abs).toLocaleString('en-IN')}`
}

/** Summary strip tailored to each vertical's true optimization objective. */
function OptimizeSummary() {
  const { optimizeResult, businessType } = useApp()
  if (!optimizeResult) return null

  const isKitchen = businessType === 'cloud_kitchen' && optimizeResult.total_monthly_profit != null
  const isWarehouse = businessType === 'warehouse' && optimizeResult.total_monthly_cost != null

  if (isWarehouse) {
    const covPct = (optimizeResult.coverage_pct ?? 0) * 100
    const covMet = !!optimizeResult.coverage_constraint_met
    const capMet = optimizeResult.capacity_constraint_met !== false
    return (
      <div className="px-4 pt-3 grid grid-cols-3 gap-2.5 text-center">
        <div className="rounded-lg px-2 py-2.5" style={{ background: 'rgb(var(--surface-raised) / 0.4)' }}>
          <div className="text-sm font-heading font-semibold text-accent tabular-nums whitespace-nowrap">
            {formatLakhsShort(optimizeResult.total_monthly_cost!)}
          </div>
          <div className="text-[9px] text-text-muted uppercase tracking-wider mt-0.5 leading-tight">Cost/mo</div>
        </div>
        <div className="rounded-lg px-2 py-2.5" style={{ background: 'rgb(var(--surface-raised) / 0.4)' }}>
          <div className="text-sm font-heading font-semibold text-text-primary tabular-nums whitespace-nowrap">
            {covPct.toFixed(0)}%
          </div>
          <div className="text-[9px] text-text-muted uppercase tracking-wider mt-0.5 leading-tight">Coverage</div>
        </div>
        <div className="rounded-lg px-2 py-2.5" style={{ background: 'rgb(var(--surface-raised) / 0.4)' }}>
          <div className="flex items-center justify-center gap-1 text-sm font-heading font-semibold text-text-primary tabular-nums whitespace-nowrap">
            <Clock className="w-3 h-3 flex-shrink-0" aria-hidden="true" />
            {optimizeResult.processing_time_seconds.toFixed(1)}s
          </div>
          <div className="text-[9px] text-text-muted uppercase tracking-wider mt-0.5 leading-tight">Time</div>
        </div>
        <div className="col-span-3 flex items-center justify-between text-[10px] text-text-muted pt-1 gap-2">
          {covMet ? (
            <span className="flex items-center gap-1 text-accent">
              <CheckCircle2 className="w-3 h-3" aria-hidden="true" /> SLA met
            </span>
          ) : (
            <span className="flex items-center gap-1" style={{ color: 'rgb(var(--profit-mid))' }}>
              <XCircle className="w-3 h-3" aria-hidden="true" /> Below target SLA
            </span>
          )}
          <span className="tabular-nums">
            {optimizeResult.avg_cost_per_delivery != null ? `₹${optimizeResult.avg_cost_per_delivery}/del · ` : ''}
            {capMet ? 'Cap. OK' : 'Cap. exceeded'}
          </span>
        </div>
      </div>
    )
  }

  return (
    <div className="px-4 pt-3 grid grid-cols-3 gap-2.5 text-center">
      <div className="rounded-lg px-2 py-2.5" style={{ background: 'rgb(var(--surface-raised) / 0.4)' }}>
        <div className="text-sm font-heading font-semibold text-accent tabular-nums whitespace-nowrap">{optimizeResult.hub_details.length}</div>
        <div className="text-[9px] text-text-muted uppercase tracking-wider mt-0.5 leading-tight">{isKitchen ? 'Kitchens' : 'Hubs'}</div>
      </div>
      <div className="rounded-lg px-2 py-2.5" style={{ background: 'rgb(var(--surface-raised) / 0.4)' }}>
        <div className="text-sm font-heading font-semibold text-text-primary tabular-nums whitespace-nowrap">
          {isKitchen ? formatLakhsShort(optimizeResult.total_monthly_profit!) : optimizeResult.total_score.toFixed(2)}
        </div>
        <div className="text-[9px] text-text-muted uppercase tracking-wider mt-0.5 leading-tight">{isKitchen ? 'Profit/mo' : 'Score'}</div>
      </div>
      <div className="rounded-lg px-2 py-2.5" style={{ background: 'rgb(var(--surface-raised) / 0.4)' }}>
        <div className="flex items-center justify-center gap-1 text-sm font-heading font-semibold text-text-primary tabular-nums whitespace-nowrap">
          <Clock className="w-3 h-3 flex-shrink-0" aria-hidden="true" />
          {optimizeResult.processing_time_seconds.toFixed(1)}s
        </div>
        <div className="text-[9px] text-text-muted uppercase tracking-wider mt-0.5 leading-tight">Time</div>
      </div>
      <div className="col-span-3 flex items-center justify-between text-[11px] text-text-muted pt-1">
        {optimizeResult.separation_constraint_met ? (
          <span className="flex items-center gap-1 text-accent">
            <CheckCircle2 className="w-3 h-3" aria-hidden="true" />
            {isKitchen ? 'Overlap limit met' : 'Separation met'}
          </span>
        ) : (
          <span className="flex items-center gap-1" style={{ color: 'rgb(var(--profit-low))' }}>
            <XCircle className="w-3 h-3" aria-hidden="true" /> Separation violated
          </span>
        )}
        <span>Eligible {optimizeResult.eligible_cells} / {optimizeResult.total_cells}</span>
      </div>
    </div>
  )
}

export function ResultsContent() {
  const { optimizeResult, businessType } = useApp()
  const isKitchen = businessType === 'cloud_kitchen'
  const isWarehouse = businessType === 'warehouse'

  return (
    <>
      <div className="px-3 pt-3">
        <MetricChips />
      </div>
      <OptimizeSummary />
      <Tabs defaultValue="top" className="flex-1 flex flex-col min-h-0 mt-2">
        <TabsList>
          <TabsTrigger value="top">Top locations</TabsTrigger>
          <TabsTrigger value="hubs">
            {isWarehouse ? 'Warehouses' : isKitchen ? 'Kitchens' : 'Optimized hubs'}
            {optimizeResult ? ` (${optimizeResult.hub_details.length})` : ''}
          </TabsTrigger>
        </TabsList>
        <TabsContent value="top" className="flex-1 overflow-y-auto">
          <TopLocations />
        </TabsContent>
        <TabsContent value="hubs" className="flex-1 overflow-y-auto">
          <OptimizerPanel />
        </TabsContent>
      </Tabs>
    </>
  )
}

export default function ResultsCard() {
  return (
    <Panel
      title="Results"
      icon={<ListChecks className="w-3.5 h-3.5 text-text-muted" />}
      collapsible
      className="w-[300px] max-h-[70vh] flex flex-col"
      bodyClassName="flex-1 overflow-y-auto flex flex-col"
    >
      <ResultsContent />
    </Panel>
  )
}
