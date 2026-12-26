import { useState } from 'react'
import { RotateCcw, Check } from 'lucide-react'
import type { EconomicParams } from '@/types/api'
import Button from '@/components/ui/Button'

interface CloudKitchenEconomicsPanelProps {
  initialAssumptions: EconomicParams
  onApply: (params: EconomicParams) => void
  onReset: () => void
  applying?: boolean
}

const CUISINE_OPTIONS = [
  { value: 'north_indian', label: 'North Indian / Meals' },
  { value: 'biryani', label: 'Biryani & Bowls' },
  { value: 'chinese_asian', label: 'Chinese / Pan-Asian' },
  { value: 'pizza_burgers', label: 'Pizza / Burgers / QSR' },
  { value: 'healthy_salads', label: 'Healthy / Salads' },
  { value: 'desserts_bakery', label: 'Desserts / Bakery / Chai' },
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
 * Editable Cloud Kitchen unit economics assumptions.
 * Every variable cost item is separated cleanly to avoid double-counting.
 */
export default function CloudKitchenEconomicsPanel({
  initialAssumptions,
  onApply,
  onReset,
  applying = false,
}: CloudKitchenEconomicsPanelProps) {
  const [draft, setDraft] = useState<EconomicParams>(() => ({
    cuisine_type: initialAssumptions.cuisine_type ?? 'north_indian',
    max_delivery_radius_km: initialAssumptions.max_delivery_radius_km ?? 5.0,
    avg_order_value: initialAssumptions.avg_order_value ?? 300,
    expected_orders_per_day: initialAssumptions.expected_orders_per_day ?? 110,
    food_cost_pct: initialAssumptions.food_cost_pct ?? 0.34,
    packaging_cost_per_order: initialAssumptions.packaging_cost_per_order ?? 18,
    platform_commission_pct: initialAssumptions.platform_commission_pct ?? 0.25,
    delivery_cost_per_order: initialAssumptions.delivery_cost_per_order ?? 20,
    other_variable_per_order: initialAssumptions.other_variable_per_order ?? 5,
    monthly_rent: initialAssumptions.monthly_rent ?? 50000,
    staff_cost: initialAssumptions.staff_cost ?? 80000,
    utilities_cost: initialAssumptions.utilities_cost ?? 30000,
    misc_fixed_cost: initialAssumptions.misc_fixed_cost ?? 40000,
    target_monthly_profit: initialAssumptions.target_monthly_profit ?? 100000,
    setup_investment: initialAssumptions.setup_investment ?? 1200000,
    hourly_capacity_orders: initialAssumptions.hourly_capacity_orders ?? 25,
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
        Each per-order variable cost is deducted separately so platform fees and rider costs are never double-counted.
      </div>

      <label htmlFor="ck-cuisine" className="block">
        <span className="text-[10px] uppercase tracking-wider text-text-muted font-heading block mb-1">
          Cuisine profile
        </span>
        <select
          id="ck-cuisine"
          value={draft.cuisine_type ?? 'north_indian'}
          onChange={e => setDraft(prev => ({ ...prev, cuisine_type: e.target.value }))}
          className="w-full rounded-lg px-2.5 py-1.5 text-xs text-text-primary focus:outline-none focus:ring-1 focus:ring-accent"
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

      <div className="grid grid-cols-2 gap-2.5">
        <NumberField
          id="ck-orders"
          label="Orders / day"
          value={draft.expected_orders_per_day ?? 110}
          onChange={v => setNum('expected_orders_per_day', Math.max(0, Math.round(v)))}
          step={5}
          suffix="/day"
        />
        <NumberField
          id="ck-aov"
          label="Avg order value"
          value={draft.avg_order_value ?? 300}
          onChange={v => setNum('avg_order_value', Math.max(0, v))}
          step={10}
          suffix="₹"
        />
        <NumberField
          id="ck-food"
          label="Food cost"
          value={Math.round((draft.food_cost_pct ?? 0.34) * 100)}
          onChange={v => setNum('food_cost_pct', Math.max(0, Math.min(100, v)) / 100)}
          step={1}
          max={100}
          suffix="%"
        />
        <NumberField
          id="ck-pkg"
          label="Packaging / order"
          value={draft.packaging_cost_per_order ?? 18}
          onChange={v => setNum('packaging_cost_per_order', Math.max(0, v))}
          step={2}
          suffix="₹"
        />
        <NumberField
          id="ck-comm"
          label="Platform fee"
          value={Math.round((draft.platform_commission_pct ?? 0.25) * 100)}
          onChange={v => setNum('platform_commission_pct', Math.max(0, Math.min(100, v)) / 100)}
          step={1}
          max={100}
          suffix="%"
        />
        <NumberField
          id="ck-rider"
          label="Delivery / order"
          value={draft.delivery_cost_per_order ?? 20}
          onChange={v => setNum('delivery_cost_per_order', Math.max(0, v))}
          step={5}
          suffix="₹"
        />
        <NumberField
          id="ck-other-var"
          label="Other var. / order"
          value={draft.other_variable_per_order ?? 5}
          onChange={v => setNum('other_variable_per_order', Math.max(0, v))}
          step={1}
          suffix="₹"
        />
        <NumberField
          id="ck-radius"
          label="Delivery radius"
          value={draft.max_delivery_radius_km ?? 5}
          onChange={v => setNum('max_delivery_radius_km', Math.max(1, Math.min(15, v)))}
          step={0.5}
          min={1}
          max={15}
          suffix="km"
        />
        <NumberField
          id="ck-rent"
          label="Monthly rent"
          value={draft.monthly_rent ?? 50000}
          onChange={v => setNum('monthly_rent', Math.max(0, v))}
          step={2500}
          suffix="₹"
        />
        <NumberField
          id="ck-staff"
          label="Staff cost"
          value={draft.staff_cost ?? 80000}
          onChange={v => setNum('staff_cost', Math.max(0, v))}
          step={5000}
          suffix="₹"
        />
        <NumberField
          id="ck-utils"
          label="Utilities"
          value={draft.utilities_cost ?? 30000}
          onChange={v => setNum('utilities_cost', Math.max(0, v))}
          step={2500}
          suffix="₹"
        />
        <NumberField
          id="ck-misc"
          label="Misc fixed"
          value={draft.misc_fixed_cost ?? 40000}
          onChange={v => setNum('misc_fixed_cost', Math.max(0, v))}
          step={2500}
          suffix="₹"
        />
        <NumberField
          id="ck-target"
          label="Target profit/mo"
          value={draft.target_monthly_profit ?? 100000}
          onChange={v => setNum('target_monthly_profit', Math.max(0, v))}
          step={10000}
          suffix="₹"
        />
        <NumberField
          id="ck-setup"
          label="Setup CAPEX"
          value={draft.setup_investment ?? 1200000}
          onChange={v => setNum('setup_investment', Math.max(0, v))}
          step={50000}
          suffix="₹"
        />
      </div>

      <div className="flex items-center gap-2 pt-1">
        <Button
          variant="primary"
          size="sm"
          className="flex-1"
          disabled={applying}
          onClick={() => onApply(draft)}
        >
          <Check className="w-3.5 h-3.5" aria-hidden="true" />
          {applying ? 'Updating…' : 'Apply assumptions'}
        </Button>
        <Button
          variant="ghost"
          size="sm"
          disabled={applying}
          onClick={onReset}
          aria-label="Reset assumptions to city defaults"
        >
          <RotateCcw className="w-3.5 h-3.5" aria-hidden="true" />
        </Button>
      </div>
    </div>
  )
}
