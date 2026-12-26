import { useEffect, useState } from 'react'
import { createPortal } from 'react-dom'
import { X, PlusCircle } from 'lucide-react'
import { createCustomCity } from '@/api/client'
import type { CityInfo } from '@/types/api'
import Button from '@/components/ui/Button'
import ErrorBanner from '@/components/ui/ErrorBanner'

interface CustomCityModalProps {
  open: boolean
  onClose: () => void
  onCreated: (city: CityInfo) => void
}

const PRESETS = [
  { name: 'Surat', min_lon: 72.74, min_lat: 21.10, max_lon: 72.92, max_lat: 21.27, pop_mean: 10500 },
  { name: 'Nagpur', min_lon: 78.98, min_lat: 21.07, max_lon: 79.18, max_lat: 21.22, pop_mean: 8500 },
  { name: 'Noida', min_lon: 77.30, min_lat: 28.48, max_lon: 77.45, max_lat: 28.63, pop_mean: 12000 },
  { name: 'Guwahati', min_lon: 91.64, min_lat: 26.10, max_lon: 91.85, max_lat: 26.22, pop_mean: 7500 },
]

export default function CustomCityModal({ open, onClose, onCreated }: CustomCityModalProps) {
  const [name, setName] = useState('Surat')
  const [minLon, setMinLon] = useState(72.74)
  const [minLat, setMinLat] = useState(21.10)
  const [maxLon, setMaxLon] = useState(72.92)
  const [maxLat, setMaxLat] = useState(21.27)
  const [popMean, setPopMean] = useState(10500)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!open) return
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [open, onClose])

  if (!open) return null

  const applyPreset = (p: typeof PRESETS[number]) => {
    setName(p.name)
    setMinLon(p.min_lon)
    setMinLat(p.min_lat)
    setMaxLon(p.max_lon)
    setMaxLat(p.max_lat)
    setPopMean(p.pop_mean)
    setError(null)
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setLoading(true)
    setError(null)
    try {
      const city = await createCustomCity({
        name: name.trim(),
        min_lon: minLon,
        min_lat: minLat,
        max_lon: maxLon,
        max_lat: maxLat,
        cell_size_meters: 500,
        pop_mean: popMean,
      })
      onCreated(city)
      onClose()
    } catch (err) {
      const msg = err && typeof err === 'object' && 'message' in err ? String((err as { message: string }).message) : 'Failed to create custom area.'
      setError(msg)
    } finally {
      setLoading(false)
    }
  }

  return createPortal(
    <div
      className="pointer-events-auto fixed inset-0 z-[2000] flex items-center justify-center p-4"
      style={{ background: 'rgb(0 0 0 / 0.65)', backdropFilter: 'blur(6px)' }}
      onClick={onClose}
    >
      <div
        className="pointer-events-auto panel w-full max-w-md p-5 relative"
        role="dialog"
        aria-modal="true"
        aria-label="Add custom city area"
        onClick={e => e.stopPropagation()}
      >
        <div className="flex items-center justify-between mb-3">
          <div className="flex items-center gap-2">
            <PlusCircle className="w-4 h-4 text-accent" aria-hidden="true" />
            <h2 className="text-sm font-heading font-semibold text-text-primary">Add custom city / area</h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close modal"
            className="p-1.5 rounded-lg hover:bg-[rgb(var(--surface-raised)/0.6)] transition-colors"
          >
            <X className="w-4 h-4 text-text-muted" />
          </button>
        </div>

        <p className="text-[11px] text-text-muted mb-3">
          Creates a 500m grid clipped with VIIRS 2024 urban footprint data. Features are currently synthetic demo proxies until local OSM/WorldPop extracts are loaded.
        </p>

        <div className="flex flex-wrap gap-1.5 mb-3">
          {PRESETS.map(p => (
            <button
              key={p.name}
              type="button"
              onClick={() => applyPreset(p)}
              className="px-2.5 py-1 rounded-md text-[10px] font-heading text-text-secondary hover:text-text-primary transition-colors"
              style={{ background: 'rgb(var(--surface-raised) / 0.6)', border: '1px solid rgb(var(--line) / 0.08)' }}
            >
              {p.name}
            </button>
          ))}
        </div>

        <form onSubmit={handleSubmit} className="space-y-3">
          <label className="block">
            <span className="text-[10px] uppercase tracking-wider text-text-muted font-heading block mb-1">Area name</span>
            <input
              type="text"
              value={name}
              onChange={e => setName(e.target.value)}
              required
              minLength={2}
              className="w-full rounded-lg px-3 py-1.5 text-xs text-text-primary focus:outline-none focus:ring-1 focus:ring-accent"
              style={{ background: 'rgb(var(--bg) / 0.8)', border: '1px solid rgb(var(--line) / 0.1)' }}
            />
          </label>

          <div className="grid grid-cols-2 gap-2.5">
            <label className="block">
              <span className="text-[10px] uppercase tracking-wider text-text-muted font-heading block mb-1">Min lat</span>
              <input type="number" step="0.01" value={minLat} onChange={e => setMinLat(Number(e.target.value))} className="w-full rounded-lg px-2.5 py-1.5 text-xs text-text-primary font-heading tabular-nums" style={{ background: 'rgb(var(--bg) / 0.8)', border: '1px solid rgb(var(--line) / 0.1)' }} />
            </label>
            <label className="block">
              <span className="text-[10px] uppercase tracking-wider text-text-muted font-heading block mb-1">Max lat</span>
              <input type="number" step="0.01" value={maxLat} onChange={e => setMaxLat(Number(e.target.value))} className="w-full rounded-lg px-2.5 py-1.5 text-xs text-text-primary font-heading tabular-nums" style={{ background: 'rgb(var(--bg) / 0.8)', border: '1px solid rgb(var(--line) / 0.1)' }} />
            </label>
            <label className="block">
              <span className="text-[10px] uppercase tracking-wider text-text-muted font-heading block mb-1">Min lon</span>
              <input type="number" step="0.01" value={minLon} onChange={e => setMinLon(Number(e.target.value))} className="w-full rounded-lg px-2.5 py-1.5 text-xs text-text-primary font-heading tabular-nums" style={{ background: 'rgb(var(--bg) / 0.8)', border: '1px solid rgb(var(--line) / 0.1)' }} />
            </label>
            <label className="block">
              <span className="text-[10px] uppercase tracking-wider text-text-muted font-heading block mb-1">Max lon</span>
              <input type="number" step="0.01" value={maxLon} onChange={e => setMaxLon(Number(e.target.value))} className="w-full rounded-lg px-2.5 py-1.5 text-xs text-text-primary font-heading tabular-nums" style={{ background: 'rgb(var(--bg) / 0.8)', border: '1px solid rgb(var(--line) / 0.1)' }} />
            </label>
          </div>

          <label className="block">
            <span className="text-[10px] uppercase tracking-wider text-text-muted font-heading block mb-1">Est. pop density / km² (starting proxy)</span>
            <input type="number" step="500" min="500" max="80000" value={popMean} onChange={e => setPopMean(Number(e.target.value))} className="w-full rounded-lg px-2.5 py-1.5 text-xs text-text-primary font-heading tabular-nums" style={{ background: 'rgb(var(--bg) / 0.8)', border: '1px solid rgb(var(--line) / 0.1)' }} />
          </label>

          {error && <ErrorBanner message={error} hint="Ensure min < max and span is <= 1.2° × 1.2°." />}

          <div className="flex justify-end gap-2 pt-1">
            <Button type="button" variant="ghost" size="sm" onClick={onClose}>Cancel</Button>
            <Button type="submit" variant="primary" size="sm" disabled={loading}>
              {loading ? 'Building grid…' : 'Create & load area'}
            </Button>
          </div>
        </form>
      </div>
    </div>,
    document.body
  )
}
