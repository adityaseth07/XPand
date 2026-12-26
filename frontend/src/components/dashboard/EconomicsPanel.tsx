import { useState } from 'react'
import { RotateCcw, Check } from 'lucide-react'
import type { EconomicParams } from '@/types/api'
import Button from '@/components/ui/Button'

interface EconomicsPanelProps {
  initialAssumptions: EconomicParams
  onApply: (params: EconomicParams) => void
  onReset: () => void
  applying?: boolean
}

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
 * User-editable Restaurant & Cafe assumptions form.
 * Explicitly separates user inputs from ML predictions so projections remain defensible.
 */
export default function EconomicsPanel({
  initialAssumptions,
  onApply,
  onReset,
  applying = false,
}: EconomicsPanelProps) {
  const [draft, setDraft] = useState<EconomicParams>(() => ({
    monthly_rent: initialAssumptions.monthly_rent ?? 120000,
    security_deposit_months: initialAssumptions.security_deposit_months ?? 6,
    seating_capacity: initialAssumptions.seating_capacity ?? 40,
    operating_hours_per_day: initialAssumptions.operating_hours_per_day ?? 12,
    avg_bill_value: initialAssumptions.avg_bill_value ?? 350,
    expected_daily_covers: initialAssumptions.expected_daily_covers ?? 120,
    food_cost_pct: initialAssumptions.food_cost_pct ?? 0.35,
    packaging_pct: initialAssumptions.packaging_pct ?? 0.04,
    delivery_sales_share: initialAssumptions.delivery_sales_share ?? 0.25,
    platform_commission_pct: initialAssumptions.platform_commission_pct ?? 0.22,
    staff_cost: initialAssumptions.staff_cost ?? 180000,
    utilities_cost: initialAssumptions.utilities_cost ?? 45000,
    misc_fixed_cost: initialAssumptions.misc_fixed_cost ?? 35000,
    setup_investment: initialAssumptions.setup_investment ?? 2500000,
  }))

  const set = (key: keyof EconomicParams, val: number) => {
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
        Adjust your real quotes & operating assumptions below to recalculate break-even and payback.
      </div>

      <div className="grid grid-cols-2 gap-2.5">
        <NumberField
          id="econ-covers"
          label="Daily covers"
          value={draft.expected_daily_covers ?? 120}
          onChange={v => set('expected_daily_covers', Math.max(0, Math.round(v)))}
          step={5}
          suffix="/day"
        />
        <NumberField
          id="econ-abv"
          label="Avg bill value"
          value={draft.avg_bill_value ?? 350}
          onChange={v => set('avg_bill_value', Math.max(0, v))}
          step={25}
          suffix="₹"
        />
        <NumberField
          id="econ-rent"
          label="Monthly rent"
          value={draft.monthly_rent ?? 120000}
          onChange={v => set('monthly_rent', Math.max(0, v))}
          step={5000}
          suffix="₹"
        />
        <NumberField
          id="econ-deposit"
          label="Deposit"
          value={draft.security_deposit_months ?? 6}
          onChange={v => set('security_deposit_months', Math.max(0, Math.min(36, Math.round(v))))}
          step={1}
          max={36}
          suffix="mo"
        />
        <NumberField
          id="econ-food"
          label="Food cost"
          value={Math.round((draft.food_cost_pct ?? 0.35) * 100)}
          onChange={v => set('food_cost_pct', Math.max(0, Math.min(100, v)) / 100)}
          step={1}
          max={100}
          suffix="%"
        />
        <NumberField
          id="econ-pkg"
          label="Packaging"
          value={Math.round((draft.packaging_pct ?? 0.04) * 100)}
          onChange={v => set('packaging_pct', Math.max(0, Math.min(100, v)) / 100)}
          step={1}
          max={100}
          suffix="%"
        />
        <NumberField
          id="econ-deliv-share"
          label="Delivery share"
          value={Math.round((draft.delivery_sales_share ?? 0.25) * 100)}
          onChange={v => set('delivery_sales_share', Math.max(0, Math.min(100, v)) / 100)}
          step={5}
          max={100}
          suffix="%"
        />
        <NumberField
          id="econ-comm"
          label="App commission"
          value={Math.round((draft.platform_commission_pct ?? 0.22) * 100)}
          onChange={v => set('platform_commission_pct', Math.max(0, Math.min(100, v)) / 100)}
          step={1}
          max={100}
          suffix="%"
        />
        <NumberField
          id="econ-staff"
          label="Staff cost"
          value={draft.staff_cost ?? 180000}
          onChange={v => set('staff_cost', Math.max(0, v))}
          step={5000}
          suffix="₹"
        />
        <NumberField
          id="econ-utils"
          label="Utilities"
          value={draft.utilities_cost ?? 45000}
          onChange={v => set('utilities_cost', Math.max(0, v))}
          step={2500}
          suffix="₹"
        />
        <NumberField
          id="econ-misc"
          label="Misc fixed"
          value={draft.misc_fixed_cost ?? 35000}
          onChange={v => set('misc_fixed_cost', Math.max(0, v))}
          step={2500}
          suffix="₹"
        />
        <NumberField
          id="econ-setup"
          label="Setup CAPEX"
          value={draft.setup_investment ?? 2500000}
          onChange={v => set('setup_investment', Math.max(0, v))}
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
