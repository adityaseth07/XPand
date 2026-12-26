import { useEffect, useMemo, useRef } from 'react'
import { MapContainer, TileLayer, useMap, CircleMarker, Circle, Polyline, Popup } from 'react-leaflet'
import L from 'leaflet'
import type { Map as LeafletMap } from 'leaflet'
import { useApp } from '@/hooks/useApp'
import { useMapFocus } from '@/hooks/useMapFocus'
import { formatPercent } from '@/lib/utils'
import { theme, profitColorHex, profitFillOpacity } from '@/lib/theme'
import { basemap } from '@/lib/basemap'
import Spinner from '@/components/ui/Spinner'

function FlyToCity({ lat, lon, zoom }: { lat: number; lon: number; zoom: number }) {
  const map = useMap()
  useEffect(() => {
    map.flyTo([lat, lon], zoom, { duration: 1.5 })
  }, [lat, lon, zoom, map])
  return null
}

function FlyToPoint() {
  const map = useMap()
  const { flyTarget } = useMapFocus()
  useEffect(() => {
    if (flyTarget) {
      map.flyTo([flyTarget.lat, flyTarget.lon], flyTarget.zoom, { duration: 1.2 })
    }
  }, [flyTarget, map])
  return null
}

const HALF_SIZE_LAT = 0.00225
const HALF_SIZE_LON = 0.0025

function formatPopupProfit(value: number): string {
  const sign = value < 0 ? '-' : ''
  const abs = Math.abs(value)
  if (abs >= 100_000) return `${sign}₹${(abs / 100_000).toFixed(1)}L/mo`
  return `${sign}₹${Math.round(abs).toLocaleString('en-IN')}/mo`
}

function GridLayer() {
  const map = useMap()
  const { predictions, setSelectedCellId, selectedCellId, optimizeResult, businessType } = useApp()
  const dimMonitorForOverlays = (businessType === 'cloud_kitchen' || businessType === 'warehouse') && !!optimizeResult
  const renderer = useMemo(() => L.canvas({ padding: 0.5 }), [])
  const groupRef = useRef<L.LayerGroup | null>(null)
  const rectsRef = useRef<Map<string, L.Rectangle>>(new Map())
  const selectedIdRef = useRef<string | null>(null)

  useEffect(() => {
    const group = L.layerGroup().addTo(map)
    groupRef.current = group
    return () => {
      group.remove()
      groupRef.current = null
    }
  }, [map])

  useEffect(() => {
    const group = groupRef.current
    if (!group) return
    group.clearLayers()
    rectsRef.current.clear()
    selectedIdRef.current = null

    for (const p of predictions) {
      const bounds: L.LatLngBoundsExpression = [
        [p.lat - HALF_SIZE_LAT, p.lon - HALF_SIZE_LON],
        [p.lat + HALF_SIZE_LAT, p.lon + HALF_SIZE_LON],
      ]
      const color = profitColorHex(p.p_profit)
      const rect = L.rectangle(bounds, {
        renderer,
        color,
        fillColor: color,
        fillOpacity: profitFillOpacity(p.p_profit, dimMonitorForOverlays),
        weight: 0,
      })
      rect.bindTooltip(
        `<div style="font-family:'Space Grotesk',monospace;font-size:12px">
          <strong>${p.grid_id}</strong><br/>
          Score: ${formatPercent(p.p_profit)}<br/>
          Status: <span style="color:${
            p.recommendation === 'open' ? theme.profitHigh : p.recommendation === 'monitor' ? theme.profitMid : theme.profitLow
          }">${p.recommendation.toUpperCase()}</span>
        </div>`,
        { sticky: true }
      )
      rect.on('click', () => setSelectedCellId(p.grid_id))
      rect.addTo(group)
      rectsRef.current.set(p.grid_id, rect)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [predictions, renderer, map, dimMonitorForOverlays])

  useEffect(() => {
    const rects = rectsRef.current
    const prevId = selectedIdRef.current
    if (prevId && prevId !== selectedCellId) {
      const prevRect = rects.get(prevId)
      const prevPred = predictions.find(p => p.grid_id === prevId)
      if (prevRect && prevPred) {
        const color = profitColorHex(prevPred.p_profit)
        prevRect.setStyle({ color, fillColor: color, fillOpacity: profitFillOpacity(prevPred.p_profit, dimMonitorForOverlays), weight: 0 })
      }
    }
    if (selectedCellId) {
      const rect = rects.get(selectedCellId)
      const pred = predictions.find(p => p.grid_id === selectedCellId)
      if (rect && pred) {
        const color = profitColorHex(pred.p_profit)
        rect.setStyle({ color: theme.accent, fillColor: color, fillOpacity: 0.9, weight: 2 })
        rect.bringToFront()
      }
    }
    selectedIdRef.current = selectedCellId
  }, [selectedCellId, predictions, dimMonitorForOverlays])

  return null
}

function HubMarkers() {
  const { optimizeResult, businessType } = useApp()
  if (!optimizeResult) return null

  const isKitchen = businessType === 'cloud_kitchen'
  const isWarehouse = businessType === 'warehouse'
  const markerColor = isKitchen ? '#fb923c' : theme.accent

  return (
    <>
      {/* Unique demand-allocation arcs produced by the Warehouse FLP solver */}
      {isWarehouse && optimizeResult.allocation_arcs?.map(arc => (
        <Polyline
          key={`${arc.warehouse_id}-${arc.demand_cluster_id}`}
          positions={[
            [arc.warehouse_lat, arc.warehouse_lon],
            [arc.demand_lat, arc.demand_lon],
          ]}
          pathOptions={{
            color: arc.within_sla ? theme.accent : theme.profitMid,
            weight: 1.4,
            opacity: 0.55,
            dashArray: '4 4',
          }}
        />
      ))}

      {optimizeResult.hub_details.map(hub => (
        <div key={hub.grid_id}>
          {isKitchen && hub.delivery_radius_km != null && (
            <Circle
              center={[hub.lat, hub.lon]}
              radius={hub.delivery_radius_km * 1000}
              pathOptions={{
                color: '#fb923c',
                fillColor: '#fb923c',
                fillOpacity: 0.08,
                weight: 1.5,
                dashArray: '6 4',
              }}
            />
          )}
          <CircleMarker
            center={[hub.lat, hub.lon]}
            radius={isWarehouse ? 13 : 12}
            pathOptions={{
              color: markerColor,
              fillColor: markerColor,
              fillOpacity: 0.32,
              weight: 3,
            }}
          >
            <Popup>
              <div className="text-xs" style={{ color: theme.text }}>
                <strong style={{ color: markerColor }}>
                  {isWarehouse ? 'Optimal warehouse' : isKitchen ? 'Optimal cloud kitchen' : 'Optimal hub'}
                </strong><br />
                Grid: {hub.grid_id}<br />
                {isWarehouse ? (
                  <>
                    {hub.total_monthly_cost != null && (
                      <>Total cost: {formatPopupProfit(hub.total_monthly_cost)}<br /></>
                    )}
                    {hub.cost_per_delivery != null && (
                      <>Cost/delivery: ₹{hub.cost_per_delivery}<br /></>
                    )}
                    {hub.assigned_clusters != null && (
                      <>Assigned zones: {hub.assigned_clusters} ({hub.utilization_pct?.toFixed(0)}% cap)<br /></>
                    )}
                  </>
                ) : (
                  <>
                    Score: {formatPercent(hub.p_profit)}<br />
                    {isKitchen && hub.monthly_operating_profit != null && (
                      <>
                        Est. profit: {formatPopupProfit(hub.monthly_operating_profit)}<br />
                        Radius: {hub.delivery_radius_km} km<br />
                      </>
                    )}
                  </>
                )}
                Status: {hub.recommendation.toUpperCase()}
              </div>
            </Popup>
          </CircleMarker>
        </div>
      ))}
    </>
  )
}

export function MapLegend() {
  const { optimizeResult, businessType } = useApp()
  const isKitchen = businessType === 'cloud_kitchen'
  const isWarehouse = businessType === 'warehouse'

  return (
    <div className="pointer-events-auto panel flex items-center gap-4 px-4 py-2.5 rounded-full">
      <div className="flex items-center gap-1.5">
        <div className="w-2.5 h-2.5 rounded-full" style={{ background: theme.profitHigh }} />
        <span className="text-[11px] text-text-secondary">High &gt;0.7</span>
      </div>
      <div className="flex items-center gap-1.5">
        <div className="w-2.5 h-2.5 rounded-full" style={{ background: theme.profitMid }} />
        <span className="text-[11px] text-text-secondary">Monitor 0.4–0.7</span>
      </div>
      <div className="flex items-center gap-1.5">
        <div className="w-2.5 h-2.5 rounded-full" style={{ background: theme.profitLow }} />
        <span className="text-[11px] text-text-secondary">Skip &lt;0.4</span>
      </div>
      {optimizeResult && (
        <div className="flex items-center gap-1.5">
          <div
            className="w-2.5 h-2.5 rounded-full"
            style={{
              background: isKitchen ? '#fb923c' : theme.accent,
              border: `2px solid ${isKitchen ? '#fb923c' : theme.accent}`,
            }}
          />
          <span className="text-[11px] text-text-secondary">
            {isWarehouse ? 'Warehouse & demand arcs' : isKitchen ? 'Selected kitchen & zone' : 'Selected hub'}
          </span>
        </div>
      )}
    </div>
  )
}

export default function CityMap() {
  const { cities, selectedCity, predictions, predictionsLoading, predictionsError } = useApp()
  const mapRef = useRef<LeafletMap | null>(null)

  const cityInfo = cities.find(c => c.key === selectedCity)
  const centerLat = cityInfo?.map_center.lat ?? 28.65
  const centerLon = cityInfo?.map_center.lon ?? 77.10
  const zoom = cityInfo?.zoom || 10.2

  return (
    <div className="fixed inset-0">
      {predictionsLoading && (
        <div className="absolute inset-0 z-[1000] flex items-center justify-center" style={{ background: 'rgb(var(--bg) / 0.85)', backdropFilter: 'blur(8px)' }}>
          <div className="flex flex-col items-center gap-3 text-center px-6">
            <Spinner />
            <span className="text-sm text-text-secondary">Scoring grid cells…</span>
            <span className="text-xs text-text-muted max-w-[220px]">
              First load can take up to a minute while the model server wakes up.
            </span>
          </div>
        </div>
      )}

      {!predictionsLoading && predictionsError && predictions.length === 0 && (
        <div className="absolute inset-0 z-[1000] flex items-center justify-center" style={{ background: 'rgb(var(--bg) / 0.85)', backdropFilter: 'blur(8px)' }}>
          <div className="flex flex-col items-center gap-2 text-center px-6 max-w-[280px]">
            <span className="text-sm" style={{ color: theme.profitLow }}>{predictionsError}</span>
          </div>
        </div>
      )}

      <MapContainer
        center={[centerLat, centerLon]}
        zoom={zoom}
        className="w-full h-full"
        zoomControl={false}
        preferCanvas
        ref={mapRef}
        style={{ background: theme.bg }}
      >
        <TileLayer
          url={basemap.url}
          attribution={basemap.attribution}
          maxNativeZoom={basemap.maxNativeZoom}
          maxZoom={basemap.maxZoom}
        />
        <TileLayer
          url={basemap.labelsUrl}
          maxNativeZoom={basemap.maxNativeZoom}
          maxZoom={basemap.maxZoom}
        />
        <FlyToCity lat={centerLat} lon={centerLon} zoom={zoom} />
        <FlyToPoint />
        {predictions.length > 0 && <GridLayer />}
        <HubMarkers />
      </MapContainer>
    </div>
  )
}
