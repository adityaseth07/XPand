import { useCallback, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ArrowLeft, Utensils, Flame, Warehouse, PlusCircle, Scale } from 'lucide-react'
import { useApp } from '@/hooks/useApp'
import { useServerStatus } from '@/hooks/useServerStatus'
import type { BusinessType, CityInfo } from '@/types/api'
import Select from '@/components/ui/Select'
import StatusDot from '@/components/ui/StatusDot'
import SearchBar from '@/components/map/SearchBar'
import { useMapFocus } from '@/hooks/useMapFocus'
import CustomCityModal from './CustomCityModal'
import ComparePanel from './ComparePanel'

function cityCoverageLabel(c: CityInfo): string {
  const count = `${c.cell_count.toLocaleString()} cells`
  if (c.coverage_status === 'full') return `${count} · Real data`
  if (c.coverage_status === 'partial') return `${count} · Partial`
  if (c.coverage_status === 'synthetic') return `${count} · Demo`
  return count
}

const VERTICAL_META: Record<BusinessType, { label: string; color: string; bg: string; border: string; icon: typeof Utensils }> = {
  restaurant: {
    label: 'Restaurants & Cafes',
    color: '#34d399',
    bg: 'rgb(52 211 153 / 0.1)',
    border: 'rgb(52 211 153 / 0.25)',
    icon: Utensils,
  },
  cloud_kitchen: {
    label: 'Cloud Kitchens',
    color: '#fb923c',
    bg: 'rgb(251 146 60 / 0.12)',
    border: 'rgb(251 146 60 / 0.3)',
    icon: Flame,
  },
  warehouse: {
    label: 'Warehouses & Hubs',
    color: '#7aa2ff',
    bg: 'rgb(122 162 255 / 0.12)',
    border: 'rgb(122 162 255 / 0.3)',
    icon: Warehouse,
  },
}

const VERTICAL_ORDER: BusinessType[] = ['restaurant', 'cloud_kitchen', 'warehouse']

export default function TopBar() {
  const navigate = useNavigate()
  const {
    cities, selectedCity, setSelectedCity, addCity, loadCityData, citiesLoading,
    businessType, setBusinessType, resetEconomicParams, compareIds,
  } = useApp()
  const { status, refresh } = useServerStatus()
  const { focusPoint } = useMapFocus()
  const [customOpen, setCustomOpen] = useState(false)
  const [compareOpen, setCompareOpen] = useState(false)

  const handleCityChange = useCallback((cityKey: string) => {
    setSelectedCity(cityKey)
    loadCityData(cityKey)
  }, [setSelectedCity, loadCityData])

  const handleCustomCreated = useCallback((city: CityInfo) => {
    addCity(city)
    setSelectedCity(city.key)
    loadCityData(city.key)
  }, [addCity, setSelectedCity, loadCityData])

  const handleCycleVertical = useCallback(() => {
    const idx = VERTICAL_ORDER.indexOf(businessType)
    const next = VERTICAL_ORDER[(idx + 1) % VERTICAL_ORDER.length]
    setBusinessType(next)
    resetEconomicParams()
    navigate(`/dashboard?type=${next}`, { replace: true })
  }, [businessType, setBusinessType, resetEconomicParams, navigate])

  const meta = VERTICAL_META[businessType] ?? VERTICAL_META.restaurant
  const PillIcon = meta.icon

  return (
    <>
      <div className="pointer-events-auto panel flex items-center gap-2.5 px-3 py-2 flex-wrap md:flex-nowrap">
        <button
          onClick={() => navigate('/')}
          aria-label="Back to home"
          className="p-1.5 rounded-lg hover:bg-[rgb(var(--surface-raised)/0.6)] transition-colors flex-shrink-0"
        >
          <ArrowLeft className="w-4 h-4 text-text-secondary" />
        </button>
        <div className="flex flex-col leading-tight flex-shrink-0">
          <span className="font-heading font-semibold text-text-primary text-sm tracking-tight">X-PAND.AI</span>
          <span className="text-[10px] text-text-muted">Geospatial Intelligence</span>
        </div>

        <div className="w-px h-6 bg-[rgb(var(--line)/0.1)] flex-shrink-0 hidden md:block" />

        <button
          onClick={handleCycleVertical}
          title="Click to switch vertical (Restaurants → Cloud Kitchens → Warehouses)"
          className="hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-[11px] font-heading font-medium flex-shrink-0 transition-colors"
          style={{ color: meta.color, background: meta.bg, border: `1px solid ${meta.border}` }}
        >
          <PillIcon className="w-3 h-3" aria-hidden="true" />
          {meta.label}
        </button>

        <Select
          value={selectedCity}
          onValueChange={handleCityChange}
          aria-label="City"
          placeholder={citiesLoading ? 'Loading…' : 'Select a city'}
          options={cities.map(c => ({ value: c.key, label: c.name, hint: cityCoverageLabel(c) }))}
        />

        <button
          type="button"
          onClick={() => setCustomOpen(true)}
          title="Add custom city or area via bounding box"
          className="inline-flex items-center gap-1 px-2 py-1.5 rounded-lg text-[11px] font-heading text-text-secondary hover:text-text-primary flex-shrink-0 transition-colors"
          style={{ background: 'rgb(var(--surface-raised) / 0.5)', border: '1px solid rgb(var(--line) / 0.08)' }}
        >
          <PlusCircle className="w-3.5 h-3.5 text-accent" aria-hidden="true" />
          <span className="hidden lg:inline">Custom area</span>
        </button>

        <div className="flex-1 min-w-[160px]">
          <SearchBar onSelect={(lat, lon) => focusPoint(lat, lon, 15)} />
        </div>

        {compareIds.length > 0 && (
          <button
            type="button"
            onClick={() => setCompareOpen(true)}
            className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-[11px] font-heading font-semibold text-accent flex-shrink-0"
            style={{ background: 'rgb(var(--accent) / 0.12)', border: '1px solid rgb(var(--accent) / 0.3)' }}
          >
            <Scale className="w-3.5 h-3.5" aria-hidden="true" />
            Compare ({compareIds.length})
          </button>
        )}

        <StatusDot status={status} compact onRetry={refresh} />
      </div>

      <CustomCityModal open={customOpen} onClose={() => setCustomOpen(false)} onCreated={handleCustomCreated} />
      <ComparePanel open={compareOpen} onClose={() => setCompareOpen(false)} />
    </>
  )
}
