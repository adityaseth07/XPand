import { createContext, useContext, useState, useCallback, useEffect, useRef, type ReactNode } from 'react'
import type {
  BusinessType,
  CityInfo,
  EconomicParams,
  PredictionResult,
  OptimizeResponse,
  GridCell,
  VerticalInfo,
  OptimizeRequest,
  TopLocation,
} from '@/types/api'
import {
  fetchCities,
  fetchVerticals,
  fetchGrid,
  fetchBatchPredictions,
  runOptimizer,
  fetchTopLocations,
} from '@/api/client'

interface AppState {
  // Business Verticals
  verticals: VerticalInfo[]
  businessType: BusinessType
  economicParams: EconomicParams

  // Cities
  cities: CityInfo[]
  selectedCity: string
  citiesLoading: boolean
  citiesError: string | null

  // Grid & Predictions
  gridCells: GridCell[]
  predictions: PredictionResult[]
  predictionsLoading: boolean
  predictionsError: string | null

  // Optimizer
  optimizeResult: OptimizeResponse | null
  optimizing: boolean
  optimizeError: string | null

  // Top locations
  topLocations: TopLocation[]
  topLoading: boolean
  topError: string | null

  // Selected cell & comparison tray (up to 3 cells)
  selectedCellId: string | null
  compareIds: string[]

  // Actions
  setBusinessType: (type: BusinessType) => void
  setEconomicParams: (params: EconomicParams) => void
  resetEconomicParams: () => void
  setSelectedCity: (city: string) => void
  addCity: (city: CityInfo) => void
  setSelectedCellId: (id: string | null) => void
  toggleCompare: (id: string) => void
  clearCompare: () => void
  loadCityData: (city: string) => Promise<void>
  runOptimize: (params: OptimizeRequest) => Promise<void>
  loadTopLocations: (city: string, n?: number) => Promise<void>
}

const AppContext = createContext<AppState | null>(null)

function errorMessage(err: unknown, fallback: string): string {
  if (err && typeof err === 'object' && 'message' in err && typeof (err as { message?: unknown }).message === 'string') {
    return (err as { message: string }).message || fallback
  }
  return fallback
}

export function AppProvider({ children }: { children: ReactNode }) {
  const [verticals, setVerticals] = useState<VerticalInfo[]>([])
  const [businessType, setBusinessType] = useState<BusinessType>('restaurant')
  const [economicParams, setEconomicParams] = useState<EconomicParams>({})

  const [cities, setCities] = useState<CityInfo[]>([])
  const [selectedCity, setSelectedCity] = useState('delhi')
  const [citiesLoading, setCitiesLoading] = useState(true)
  const [citiesError, setCitiesError] = useState<string | null>(null)

  const [gridCells, setGridCells] = useState<GridCell[]>([])
  const [predictions, setPredictions] = useState<PredictionResult[]>([])
  const [predictionsLoading, setPredictionsLoading] = useState(false)
  const [predictionsError, setPredictionsError] = useState<string | null>(null)

  const [optimizeResult, setOptimizeResult] = useState<OptimizeResponse | null>(null)
  const [optimizing, setOptimizing] = useState(false)
  const [optimizeError, setOptimizeError] = useState<string | null>(null)

  const [topLocations, setTopLocations] = useState<TopLocation[]>([])
  const [topLoading, setTopLoading] = useState(false)
  const [topError, setTopError] = useState<string | null>(null)

  const [selectedCellId, setSelectedCellId] = useState<string | null>(null)
  const [compareIds, setCompareIds] = useState<string[]>([])

  const cityReqId = useRef(0)
  const topReqId = useRef(0)

  useEffect(() => {
    fetchVerticals()
      .then(setVerticals)
      .catch(() => setVerticals([]))
  }, [])

  useEffect(() => {
    setCitiesLoading(true)
    setCitiesError(null)
    fetchCities()
      .then(setCities)
      .catch(err => setCitiesError(errorMessage(err, 'Could not load cities.')))
      .finally(() => setCitiesLoading(false))
  }, [])

  const resetEconomicParams = useCallback(() => {
    setEconomicParams({})
  }, [])

  const addCity = useCallback((city: CityInfo) => {
    setCities(prev => {
      const exists = prev.some(c => c.key === city.key)
      return exists ? prev.map(c => (c.key === city.key ? city : c)) : [...prev, city]
    })
  }, [])

  const toggleCompare = useCallback((id: string) => {
    setCompareIds(prev => {
      if (prev.includes(id)) return prev.filter(x => x !== id)
      if (prev.length >= 3) return [...prev.slice(1), id]
      return [...prev, id]
    })
  }, [])

  const clearCompare = useCallback(() => {
    setCompareIds([])
  }, [])

  const loadCityData = useCallback(async (city: string) => {
    const reqId = ++cityReqId.current
    setPredictionsLoading(true)
    setPredictionsError(null)
    setOptimizeResult(null)
    setOptimizeError(null)
    setSelectedCellId(null)
    setCompareIds([])
    try {
      const grid = await fetchGrid(city)
      if (cityReqId.current !== reqId) return

      const locations = grid.map(c => ({
        lat: c.lat,
        lon: c.lon,
        grid_id: c.grid_id,
      }))
      const preds = await fetchBatchPredictions(locations, city, businessType)
      if (cityReqId.current !== reqId) return

      setGridCells(grid)
      setPredictions(preds)
    } catch (err) {
      if (cityReqId.current !== reqId) return
      console.error('Failed to load city data:', err)
      setPredictionsError(errorMessage(err, 'Could not load this city’s predictions.'))
    } finally {
      if (cityReqId.current === reqId) setPredictionsLoading(false)
    }
  }, [businessType])

  const runOptimize = useCallback(async (params: OptimizeRequest) => {
    setOptimizing(true)
    setOptimizeError(null)
    try {
      const result = await runOptimizer({ ...params, business_type: businessType })
      setOptimizeResult(result)
    } catch (err) {
      console.error('Optimizer failed:', err)
      setOptimizeError(errorMessage(err, 'The optimizer failed to run.'))
    } finally {
      setOptimizing(false)
    }
  }, [businessType])

  const loadTopLocations = useCallback(async (city: string, n: number = 10) => {
    const reqId = ++topReqId.current
    setTopLoading(true)
    setTopError(null)
    try {
      const data = await fetchTopLocations(city, n, 0.0, businessType)
      if (topReqId.current !== reqId) return
      setTopLocations(data.top_locations)
    } catch (err) {
      if (topReqId.current !== reqId) return
      console.error('Failed to load top locations:', err)
      setTopError(errorMessage(err, 'Could not load top locations.'))
    } finally {
      if (topReqId.current === reqId) setTopLoading(false)
    }
  }, [businessType])

  return (
    <AppContext.Provider
      value={{
        verticals,
        businessType,
        economicParams,
        cities,
        selectedCity,
        citiesLoading,
        citiesError,
        gridCells,
        predictions,
        predictionsLoading,
        predictionsError,
        optimizeResult,
        optimizing,
        optimizeError,
        topLocations,
        topLoading,
        topError,
        selectedCellId,
        compareIds,
        setBusinessType,
        setEconomicParams,
        resetEconomicParams,
        setSelectedCity,
        addCity,
        setSelectedCellId,
        toggleCompare,
        clearCompare,
        loadCityData,
        runOptimize,
        loadTopLocations,
      }}
    >
      {children}
    </AppContext.Provider>
  )
}

export function useApp() {
  const ctx = useContext(AppContext)
  if (!ctx) throw new Error('useApp must be used within AppProvider')
  return ctx
}
