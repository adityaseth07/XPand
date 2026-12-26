import { useState } from 'react'
import { Loader2, Zap, SlidersHorizontal } from 'lucide-react'
import { useApp } from '@/hooks/useApp'
import Panel from '@/components/ui/Panel'
import Slider from '@/components/ui/Slider'
import Button from '@/components/ui/Button'
import ErrorBanner from '@/components/ui/ErrorBanner'

const CUISINE_OPTIONS = [
  { value: 'north_indian', label: 'North Indian / Meals' },
  { value: 'biryani', label: 'Biryani & Bowls' },
  { value: 'chinese_asian', label: 'Chinese / Pan-Asian' },
  { value: 'pizza_burgers', label: 'Pizza / Burgers / QSR' },
  { value: 'healthy_salads', label: 'Healthy / Salads' },
  { value: 'desserts_bakery', label: 'Desserts / Bakery / Chai' },
]

const WAREHOUSE_SUBTYPES = [
  { value: 'last_mile', label: 'Last-Mile Fulfilment Hub' },
  { value: 'regional_dc', label: 'Regional Distribution Centre' },
  { value: 'cold_storage', label: 'Cold-Storage Warehouse' },
]

/** Vertical-aware optimizer controls shared between desktop card & mobile bottom sheet. */
export function OptimizerControlsContent() {
  const {
    selectedCity, businessType, predictions, predictionsLoading,
    optimizing, optimizeError, runOptimize,
  } = useApp()

  const isKitchen = businessType === 'cloud_kitchen'
  const isWarehouse = businessType === 'warehouse'

  // Restaurant controls
  const [minProb, setMinProb] = useState(0.5)
  const [maxHubs, setMaxHubs] = useState(10)
  const [minSep, setMinSep] = useState(2.0)

  // Cloud Kitchen controls
  const [maxOverlapPct, setMaxOverlapPct] = useState(35)
  const [deliveryRadiusKm, setDeliveryRadiusKm] = useState(4.5)
  const [minMonthlyProfitLakhs, setMinMonthlyProfitLakhs] = useState(0.0)
  const [cuisineType, setCuisineType] = useState('north_indian')

  // Warehouse FLP controls (no forced min_separation_km by default!)
  const [warehouseType, setWarehouseType] = useState('last_mile')
  const [maxWarehouses, setMaxWarehouses] = useState(4)
  const [targetCoveragePct, setTargetCoveragePct] = useState(85)
  const [maxDeliveryHours, setMaxDeliveryHours] = useState(2.0)
  const [capacityPerWarehouse, setCapacityPerWarehouse] = useState(5000)

  const handleOptimize = () => {
    if (isWarehouse) {
      runOptimize({
        max_hubs: maxWarehouses,
        min_separation_km: 0,
        min_prob_threshold: 0,
        city: selectedCity,
        business_type: 'warehouse',
        warehouse_type: warehouseType,
        target_coverage_pct: targetCoveragePct / 100,
        max_delivery_hours: maxDeliveryHours,
        capacity_per_warehouse: capacityPerWarehouse,
      })
      return
    }

    if (isKitchen) {
      runOptimize({
        max_hubs: maxHubs,
        min_separation_km: 0,
        min_prob_threshold: 0,
        city: selectedCity,
        business_type: 'cloud_kitchen',
        max_overlap_pct: maxOverlapPct / 100,
        delivery_radius_km: deliveryRadiusKm,
        min_monthly_profit: minMonthlyProfitLakhs * 100_000,
        cuisine_type: cuisineType,
      })
      return
    }

    runOptimize({
      max_hubs: maxHubs,
      min_separation_km: minSep,
      min_prob_threshold: minProb,
      city: selectedCity,
      business_type: 'restaurant',
    })
  }

  return (
    <>
      {isWarehouse ? (
        <>
          <label htmlFor="opt-wh-type" className="block mb-3">
            <span className="text-[11px] text-text-secondary block mb-1.5">Warehouse type</span>
            <select
              id="opt-wh-type"
              value={warehouseType}
              onChange={e => setWarehouseType(e.target.value)}
              className="w-full rounded-lg px-2.5 py-2 text-xs text-text-primary focus:outline-none focus:ring-1 focus:ring-accent"
              style={{
                background: 'rgb(var(--bg) / 0.85)',
                border: '1px solid rgb(var(--line) / 0.1)',
              }}
            >
              {WAREHOUSE_SUBTYPES.map(opt => (
                <option key={opt.value} value={opt.value}>{opt.label}</option>
              ))}
            </select>
          </label>
          <Slider id="max-warehouses" label="Max warehouses" value={maxWarehouses} onChange={setMaxWarehouses} min={1} max={12} step={1} formatValue={v => String(v)} />
          <Slider id="target-coverage" label="Target coverage" value={targetCoveragePct} onChange={setTargetCoveragePct} min={40} max={100} step={5} formatValue={v => `${v}%`} />
          <Slider id="max-hours" label="Max delivery time" value={maxDeliveryHours} onChange={setMaxDeliveryHours} min={0.5} max={8} step={0.5} formatValue={v => `${v.toFixed(1)} hr`} />
          <Slider id="wh-capacity" label="Capacity / site" value={capacityPerWarehouse} onChange={setCapacityPerWarehouse} min={1000} max={25000} step={500} formatValue={v => `${(v / 1000).toFixed(1)}k/d`} />
          <p className="text-[10px] text-text-muted leading-snug mb-3">
            Minimizes total network cost (facility + inbound + outbound + labour + inventory) with unique-demand allocation (no forced separation).
          </p>
        </>
      ) : isKitchen ? (
        <>
          <label htmlFor="opt-cuisine" className="block mb-3">
            <span className="text-[11px] text-text-secondary block mb-1.5">Cuisine type</span>
            <select
              id="opt-cuisine"
              value={cuisineType}
              onChange={e => setCuisineType(e.target.value)}
              className="w-full rounded-lg px-2.5 py-2 text-xs text-text-primary focus:outline-none focus:ring-1 focus:ring-accent"
              style={{
                background: 'rgb(var(--bg) / 0.85)',
                border: '1px solid rgb(var(--line) / 0.1)',
              }}
            >
              {CUISINE_OPTIONS.map(opt => (
                <option key={opt.value} value={opt.value}>{opt.label}</option>
              ))}
            </select>
          </label>
          <Slider id="max-kitchens" label="Max kitchens" value={maxHubs} onChange={setMaxHubs} min={1} max={30} step={1} formatValue={v => String(v)} />
          <Slider id="delivery-radius" label="Delivery radius (km)" value={deliveryRadiusKm} onChange={setDeliveryRadiusKm} min={2} max={10} step={0.5} formatValue={v => v.toFixed(1)} />
          <Slider id="max-overlap" label="Max zone overlap (%)" value={maxOverlapPct} onChange={setMaxOverlapPct} min={0} max={80} step={5} formatValue={v => `${v}%`} />
          <Slider id="min-profit" label="Min profit / mo" value={minMonthlyProfitLakhs} onChange={setMinMonthlyProfitLakhs} min={0} max={5} step={0.25} formatValue={v => `₹${v.toFixed(2)}L`} />
        </>
      ) : (
        <>
          <Slider id="min-probability" label="Min probability" value={minProb} onChange={setMinProb} min={0} max={1} step={0.05} formatValue={v => v.toFixed(2)} />
          <Slider id="max-hubs" label="Max hubs" value={maxHubs} onChange={setMaxHubs} min={1} max={50} step={1} formatValue={v => String(v)} />
          <Slider id="min-separation" label="Min separation (km)" value={minSep} onChange={setMinSep} min={0.5} max={10} step={0.5} formatValue={v => v.toFixed(1)} />
        </>
      )}

      <Button
        variant="primary"
        size="lg"
        onClick={handleOptimize}
        disabled={optimizing || predictionsLoading || predictions.length === 0}
        className="w-full mt-1"
      >
        {optimizing ? (
          <>
            <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" />
            Solving…
          </>
        ) : (
          <>
            <Zap className="w-4 h-4" aria-hidden="true" />
            {isWarehouse ? 'Optimize network' : isKitchen ? 'Optimize kitchens' : 'Run optimizer'}
          </>
        )}
      </Button>

      {optimizeError && (
        <ErrorBanner
          message={optimizeError}
          hint="Check that the API server is running and inspect backend logs if it returned HTTP 500."
          onRetry={handleOptimize}
          className="mt-3"
        />
      )}
    </>
  )
}

export default function ControlsCard() {
  const { businessType } = useApp()
  const title = businessType === 'warehouse'
    ? 'Network optimizer'
    : businessType === 'cloud_kitchen'
    ? 'Kitchen optimizer'
    : 'Optimizer controls'
  return (
    <Panel title={title} icon={<SlidersHorizontal className="w-3.5 h-3.5 text-text-muted" />} collapsible className="w-[280px]" bodyClassName="p-4">
      <OptimizerControlsContent />
    </Panel>
  )
}
