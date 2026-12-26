import { useState } from 'react'
import { RotateCcw, Check } from 'lucide-react'
import type { EconomicParams } from '@/types/api'
import Button from '@/components/ui/Button'

interface WarehouseEconomicsPanelProps {
  initialAssumptions: EconomicParams
  onApply: (params: EconomicParams) => void
  onReset: () => void
  applying?: boolean
}

const SUBTYPE_OPTIONS = [
  { value: 'last_mile', label: 'Last-Mile Fulfilment Hub' },
  { value: 'regional_dc', label: 'Regional Distribution Centre' },
  { value: 'cold_storage', label: 'Cold-Storage Warehouse' },
]

function NumberField({
  id,
  label,
  value,
  onChange,
  step = 1,
  min = 0,
  max,
  suffix,
}: {
  id: string
  label: string
  value: number
  onChange: (val: number) => void
  step?: number
  min?: number
  max?: number
  suffix?: string
}) {
  return (
    <label htmlFor={id} className="block">
      <span className="text-[10px] uppercase tracking-wider text-text-muted font-heading block mb-1">
        {label}
      </span>
      <div className="relative">
        <input
          id={id}
          type="number"
          value={Number.isFinite(value) ? value : 0}
          min={min}
          max={max}
          step={step}
          onChange={e => onChange(Number(e.target.value))}
          className="w-full rounded-lg px-2.5 py-1.5 text-xs text-text-primary font-heading tabular-nums focus:outline-none focus:ring-1 focus:ring-accent"
          style={{
            background: 'rgb(var(--bg) / 0.7)',
            border: '1px solid rgb(var(--line) / 0.1)',
          }}
        />
        {suffix && (
          <span className="absolute right-2.5 top-1/2 -translate-y-1/2 text-[10px] text-text-subtle pointer-events-none">
            {suffix}
          </span>
        )}
      </div>
    </label>
  )
}

/**
 * Editable Warehouse & Delivery Hub Total Logistics Cost assumptions.
 */
export default function WarehouseEconomicsPanel({
  initialAssumptions,
  onApply,
  onReset,
  applying = false,
}: WarehouseEconomicsPanelProps) {
  const [draft, setDraft] = useState<EconomicParams>(() => ({
    warehouse_type: initialAssumptions.warehouse_type ?? 'last_mile',
    facility_sqft: initialAssumptions.facility_sqft ?? 8000,
    rent_per_sqft: initialAssumptions.rent_per_sqft ?? 48,
    staff_count: initialAssumptions.staff_count ?? 22,
    avg_monthly_wage: initialAssumptions.avg_monthly_wage ?? 18500,
    daily_shipment_volume: initialAssumptions.daily_shipment_volume ?? 3000,
    capacity_units_per_day: initialAssumptions.capacity_units_per_day ?? 4500,
    inbound_distance_km: initialAssumptions.inbound_distance_km ?? 18,
    inbound_cost_per_unit_km: initialAssumptions.inbound_cost_per_unit_km ?? 0.45,
    outbound_avg_distance_km: initialAssumptions.outbound_avg_distance_km ?? 4.5,
    outbound_cost_per_unit_km: initialAssumptions.outbound_cost_per_unit_km ?? 1.65,
    avg_inventory_value: initialAssumptions.avg_inventory_value ?? 4000000,
    annual_holding_rate: initialAssumptions.annual_holding_rate ?? 0.16,
    refrigeration_power_monthly: initialAssumptions.refrigeration_power_monthly ?? 0,
  }))

  const setNum = (key: keyof EconomicParams, val: number) => {
    setDraft(prev => ({ ...prev, [key]: val }))
  }

  return (
    <div
      className="rounded-xl p-3.5 space-y-3 mt-3"
      style={{
        background: 'rgb(var(--surface-raised) / 0.45)',
        border: '1px solid rgb(var(--line) / 0.08)',
      }}
    >
      <div className="text-[11px] text-text-secondary">
        Adjust facility, freight, labour, and inventory assumptions to recompute Total Logistics Cost.
      </div>

      <label htmlFor="wh-subtype" className="block">
        <span className="text-[10px] uppercase tracking-wider text-text-muted font-heading block mb-1">
          Warehouse type
        </span>
        <select
          id="wh-subtype"
          value={draft.warehouse_type ?? 'last_mile'}
          onChange={e => setDraft(prev => ({ ...prev, warehouse_type: e.target.value }))}
          className="w-full rounded-lg px-2.5 py-1.5 text-xs text-text-primary focus:outline-none focus:ring-1 focus:ring-accent"
          style={{
            background: 'rgb(var(--bg) / 0.85)',
            border: '1px solid rgb(var(--line) / 0.1)',
          }}
        >
          {SUBTYPE_OPTIONS.map(opt => (
            <option key={opt.value} value={opt.value}>{opt.label}</option>
          ))}
        </select>
      </label>

      <div className="grid grid-cols-2 gap-2.5">
        <NumberField id="wh-sqft" label="Area" value={draft.facility_sqft ?? 8000} onChange={v => setNum('facility_sqft', Math.max(500, Math.round(v)))} step={500} suffix="sqft" />
        <NumberField id="wh-rent" label="Rent / sqft" value={draft.rent_per_sqft ?? 48} onChange={v => setNum('rent_per_sqft', Math.max(0, v))} step={2} suffix="₹" />
        <NumberField id="wh-vol" label="Daily volume" value={draft.daily_shipment_volume ?? 3000} onChange={v => setNum('daily_shipment_volume', Math.max(0, Math.round(v)))} step={250} suffix="/day" />
        <NumberField id="wh-cap" label="Capacity" value={draft.capacity_units_per_day ?? 4500} onChange={v => setNum('capacity_units_per_day', Math.max(1, Math.round(v)))} step={250} suffix="/day" />
        <NumberField id="wh-staff" label="Staff count" value={draft.staff_count ?? 22} onChange={v => setNum('staff_count', Math.max(0, Math.round(v)))} step={1} />
        <NumberField id="wh-wage" label="Avg wage / mo" value={draft.avg_monthly_wage ?? 18500} onChange={v => setNum('avg_monthly_wage', Math.max(0, v))} step={500} suffix="₹" />
        <NumberField id="wh-in-km" label="Inbound dist." value={draft.inbound_distance_km ?? 18} onChange={v => setNum('inbound_distance_km', Math.max(0, v))} step={2} suffix="km" />
        <NumberField id="wh-in-rate" label="Inbound rate" value={draft.inbound_cost_per_unit_km ?? 0.45} onChange={v => setNum('inbound_cost_per_unit_km', Math.max(0, v))} step={0.05} suffix="₹/km" />
        <NumberField id="wh-out-km" label="Outbound dist." value={draft.outbound_avg_distance_km ?? 4.5} onChange={v => setNum('outbound_avg_distance_km', Math.max(0, v))} step={0.5} suffix="km" />
        <NumberField id="wh-out-rate" label="Outbound rate" value={draft.outbound_cost_per_unit_km ?? 1.65} onChange={v => setNum('outbound_cost_per_unit_km', Math.max(0, v))} step={0.1} suffix="₹/km" />
        <NumberField id="wh-inv" label="Inventory value" value={draft.avg_inventory_value ?? 4000000} onChange={v => setNum('avg_inventory_value', Math.max(0, v))} step={500000} suffix="₹" />
        <NumberField id="wh-hold" label="Holding rate" value={Math.round((draft.annual_holding_rate ?? 0.16) * 100)} onChange={v => setNum('annual_holding_rate', Math.max(0, Math.min(100, v)) / 100)} step={1} max={100} suffix="%/yr" />
        {draft.warehouse_type === 'cold_storage' && (
          <div className="col-span-2">
            <NumberField id="wh-cold" label="Refrigeration power / mo" value={draft.refrigeration_power_monthly ?? 240000} onChange={v => setNum('refrigeration_power_monthly', Math.max(0, v))} step={10000} suffix="₹" />
          </div>
        )}
      </div>

      <div className="flex items-center gap-2 pt-1">
        <Button variant="primary" size="sm" className="flex-1" disabled={applying} onClick={() => onApply(draft)}>
          <Check className="w-3.5 h-3.5" aria-hidden="true" />
          {applying ? 'Updating…' : 'Apply assumptions'}
        </Button>
        <Button variant="ghost" size="sm" disabled={applying} onClick={onReset} aria-label="Reset assumptions">
          <RotateCcw className="w-3.5 h-3.5" aria-hidden="true" />
        </Button>
      </div>
    </div>
  )
}
