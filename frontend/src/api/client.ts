import axios from 'axios'
import type {
  BusinessType,
  CityInfo,
  CustomCityRequest,
  EconomicParams,
  EconomicsRequest,
  EconomicsResponse,
  GridCell,
  LocationInput,
  PredictResponse,
  PredictionResult,
  OptimizeRequest,
  OptimizeResponse,
  ReportRequest,
  TopLocationsResponse,
  GeocodeResponse,
  SystemStatus,
  SearchResult,
  VerticalInfo,
} from '@/types/api'

// In dev, Vite proxy rewrites /api/* → http://localhost:8000/*
// In production, configure accordingly
const API_BASE = '/api'

const api = axios.create({
  baseURL: API_BASE,
  timeout: 300_000, // 5 min for large batch ops
  headers: { 'Content-Type': 'application/json' },
})

// ─── Verticals ──────────────────────────────────────
export async function fetchVerticals(): Promise<VerticalInfo[]> {
  const { data } = await api.get<{ verticals: VerticalInfo[] }>('/verticals')
  return data.verticals
}

// ─── Cities ─────────────────────────────────────────
export async function fetchCities(): Promise<CityInfo[]> {
  const { data } = await api.get<{ cities: CityInfo[] }>('/cities')
  return data.cities
}

// ─── Grid ───────────────────────────────────────────
export async function fetchGrid(city: string): Promise<GridCell[]> {
  const { data } = await api.get<GridCell[]>('/grid', { params: { city } })
  return data
}

// ─── Batch Predict ──────────────────────────────────
export async function fetchBatchPredictions(
  locations: LocationInput[],
  city: string,
  businessType: BusinessType = 'restaurant'
): Promise<PredictionResult[]> {
  const { data } = await api.post<PredictResponse>('/batch', {
    locations,
    city,
    business_type: businessType,
  })
  return data.predictions
}

// ─── Single Predict (with SHAP + Economics + Provenance) ──
export async function fetchPrediction(
  location: LocationInput,
  city: string,
  businessType: BusinessType = 'restaurant',
  economicParams?: EconomicParams
): Promise<PredictionResult> {
  const { data } = await api.post<PredictResponse>('/predict', {
    locations: [location],
    city,
    business_type: businessType,
    economic_params: economicParams,
  })
  return data.predictions[0]
}

// ─── Standalone Economics Calculator ────────────────
export async function calculateEconomics(
  params: EconomicsRequest
): Promise<EconomicsResponse> {
  const { data } = await api.post<EconomicsResponse>('/economics', params)
  return data
}

// ─── Optimize ───────────────────────────────────────
export async function runOptimizer(
  params: OptimizeRequest
): Promise<OptimizeResponse> {
  const { data } = await api.post<OptimizeResponse>('/optimize', {
    business_type: 'restaurant',
    ...params,
  })
  return data
}

// ─── Top Locations ──────────────────────────────────
export async function fetchTopLocations(
  city: string,
  n: number = 10,
  minProb: number = 0.0,
  businessType: BusinessType = 'restaurant'
): Promise<TopLocationsResponse> {
  const { data } = await api.get<TopLocationsResponse>('/top', {
    params: { city, n, min_prob: minProb, business_type: businessType },
  })
  return data
}

// ─── Geocode ────────────────────────────────────────
export async function reverseGeocode(
  lat: number,
  lon: number
): Promise<GeocodeResponse> {
  const { data } = await api.get<GeocodeResponse>('/geocode', {
    params: { lat, lon },
  })
  return data
}

// ─── System Status ──────────────────────────────────
export async function fetchStatus(): Promise<SystemStatus> {
  const { data } = await api.get<SystemStatus>('/status')
  return data
}

// ─── Forward Geocoding Search ───────────────────────
export async function searchLocation(
  query: string,
  limit: number = 5
): Promise<SearchResult[]> {
  const { data } = await api.get<{ results: SearchResult[] }>('/search', {
    params: { q: query, limit },
  })
  return data.results
}

// ─── Custom City Bounding Box ───────────────────────
export async function createCustomCity(
  req: CustomCityRequest
): Promise<CityInfo> {
  const { data } = await api.post<CityInfo>('/cities/custom', req)
  return data
}

// ─── Report Export (CSV / JSON download) ────────────
export async function downloadReport(req: ReportRequest): Promise<void> {
  const resp = await api.post('/report', req, { responseType: 'blob' })
  const blob = new Blob([resp.data], {
    type: req.format === 'csv' ? 'text/csv;charset=utf-8;' : 'application/json',
  })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = `xpand_${req.city}_${req.business_type}_report.${req.format}`
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
  URL.revokeObjectURL(url)
}
