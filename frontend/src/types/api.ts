// ─── TypeScript types matching api/schemas.py ───

export type BusinessType = 'restaurant' | 'cloud_kitchen' | 'warehouse'

export interface LocationInput {
  lat: number
  lon: number
  grid_id?: string
}

export interface EconomicParams {
  // Shared
  monthly_rent?: number
  security_deposit_months?: number
  operating_hours_per_day?: number
  operating_days_per_month?: number
  food_cost_pct?: number
  platform_commission_pct?: number
  staff_cost?: number
  utilities_cost?: number
  misc_fixed_cost?: number
  setup_investment?: number

  // Restaurant & Cafe specific
  seating_capacity?: number
  avg_bill_value?: number
  expected_daily_covers?: number
  packaging_pct?: number
  delivery_sales_share?: number

  // Cloud Kitchen specific
  cuisine_type?: string
  max_delivery_radius_km?: number
  avg_order_value?: number
  expected_orders_per_day?: number
  packaging_cost_per_order?: number
  delivery_cost_per_order?: number
  other_variable_per_order?: number
  target_monthly_profit?: number
  hourly_capacity_orders?: number

  // Warehouse & Delivery Hub specific
  warehouse_type?: string
  facility_sqft?: number
  rent_per_sqft?: number
  utilities_monthly?: number
  maintenance_monthly?: number
  refrigeration_power_monthly?: number
  staff_count?: number
  avg_monthly_wage?: number
  daily_shipment_volume?: number
  capacity_units_per_day?: number
  inbound_distance_km?: number
  inbound_cost_per_unit_km?: number
  outbound_avg_distance_km?: number
  outbound_cost_per_unit_km?: number
  avg_inventory_value?: number
  annual_holding_rate?: number
  target_coverage_pct?: number
  max_delivery_hours?: number
  monthly_facility_budget?: number
}

export interface SHAPDriver {
  feature: string
  impact: number
}

export interface FeatureProvenanceItem {
  name: string
  provenance: 'observed' | 'public_proxy' | 'estimated' | 'user_input' | 'synthetic'
  source: string
  description: string
  category: string
  used_by_current_model: boolean
}

export interface DataProvenanceSummary {
  level: 'high' | 'moderate' | 'low'
  observed_count: number
  proxy_count: number
  estimated_count: number
  synthetic_count: number
  total_features: number
  real_or_proxy_ratio: number
  labels_are_synthetic: boolean
  disclosure: string
  feature_breakdown: FeatureProvenanceItem[]
}

export interface GeoContext {
  elevation_m: number | null
  flood_risk_score: number | null
  elevation_source: string | null
}

export interface DeliveryCatchment {
  method: 'osrm_network' | 'estimated_proxy'
  effective_speed_kmh: number
  congestion_index: number
  radius_15min_km: number
  radius_30min_km: number
  max_delivery_radius_km: number
  reachable_pop_15min: number
  reachable_pop_30min: number
  note: string
}

export interface RestaurantEconomics {
  business_type: 'restaurant'
  demand_index: number | null
  monthly_covers: number
  avg_bill_value: number
  projected_monthly_revenue: number
  variable_costs: number
  food_and_packaging_cost: number
  platform_commission_cost: number
  monthly_contribution: number
  contribution_margin_ratio: number
  fixed_costs: number
  monthly_operating_cost: number
  monthly_operating_profit: number
  break_even_revenue: number | null
  break_even_covers_per_day: number | null
  estimated_setup_cost: number
  security_deposit: number
  total_initial_cash: number
  breakeven_months: number | null
  payback_months: number | null
  cash_payback_months: number | null
  annualized_roi_pct: number | null
  rent_to_sales_ratio: number | null
  is_profitable_under_assumptions: boolean
  assumptions_used: EconomicParams & Record<string, number>
  is_user_configured: boolean
  disclaimer: string
}

export interface CloudKitchenEconomics {
  business_type: 'cloud_kitchen'
  cuisine_type: string
  demand_index: number | null
  expected_orders_per_day: number
  monthly_orders: number
  avg_order_value: number
  projected_monthly_revenue: number
  food_cost_per_order: number
  packaging_cost_per_order: number
  platform_fee_per_order: number
  delivery_cost_per_order: number
  other_variable_per_order: number
  variable_cost_per_order: number
  contribution_per_order: number
  contribution_margin_ratio: number
  variable_costs: number
  monthly_contribution: number
  fixed_costs: number
  monthly_operating_cost: number
  monthly_operating_profit: number
  breakeven_orders_per_day: number | null
  target_monthly_profit: number
  target_profit_orders_per_day: number | null
  meets_target_profit: boolean
  daily_capacity_orders: number
  capacity_utilization_pct: number
  estimated_setup_cost: number
  security_deposit: number
  total_initial_cash: number
  payback_months: number | null
  cash_payback_months: number | null
  annualized_roi_pct: number | null
  is_profitable_under_assumptions: boolean
  assumptions_used: EconomicParams & Record<string, number | string>
  is_user_configured: boolean
  disclaimer: string
}

export interface WarehouseEconomics {
  business_type: 'warehouse'
  warehouse_type: string
  warehouse_type_label: string
  monthly_rent: number
  facility_cost: number
  inbound_transport_cost: number
  outbound_transport_cost: number
  labour_cost: number
  inventory_holding_cost: number
  fixed_monthly_cost: number
  total_monthly_cost: number
  cost_per_delivery: number | null
  daily_shipment_volume: number
  monthly_shipment_volume: number
  capacity_units_per_day: number
  capacity_utilization_pct: number
  avg_outbound_distance_km: number
  is_within_facility_budget: boolean
  cost_breakdown: Array<{ category: string; amount: number }>
  assumptions_used: EconomicParams & Record<string, number | string>
  is_user_configured: boolean
  disclaimer: string
}

export type VerticalEconomics = RestaurantEconomics | CloudKitchenEconomics | WarehouseEconomics

export interface EconomicsRequest {
  city: string
  business_type?: BusinessType
  grid_id?: string
  ml_probability?: number
  economic_params?: EconomicParams
}

export interface EconomicsResponse {
  city: string
  business_type: string
  grid_id: string | null
  economics: VerticalEconomics
  delivery_catchment?: DeliveryCatchment | null
  data_confidence: DataProvenanceSummary | null
}

export interface PredictionResult {
  grid_id: string
  lat: number
  lon: number
  p_profit: number
  ci_lower: number | null
  ci_upper: number | null
  estimated_cost: number | null
  recommendation: string
  shap_drivers: SHAPDriver[]
  is_cold_start: boolean
  business_type?: BusinessType
  economics?: VerticalEconomics | null
  delivery_catchment?: DeliveryCatchment | null
  data_confidence?: DataProvenanceSummary | null
  geo_context?: GeoContext | null
}

export interface PredictResponse {
  predictions: PredictionResult[]
  city: string
  business_type?: BusinessType
  data_confidence?: DataProvenanceSummary | null
}

export interface AllocationArc {
  warehouse_id: string
  warehouse_lat: number
  warehouse_lon: number
  demand_cluster_id: string
  demand_lat: number
  demand_lon: number
  daily_demand: number
  distance_km: number
  est_hours: number
  within_sla: boolean
}

export interface HubDetail {
  grid_id: string
  lat: number
  lon: number
  p_profit: number
  recommendation: string
  monthly_operating_profit?: number | null
  delivery_radius_km?: number | null
  total_monthly_cost?: number | null
  cost_per_delivery?: number | null
  assigned_demand_daily?: number | null
  assigned_clusters?: number | null
  utilization_pct?: number | null
  capacity_units_per_day?: number | null
  avg_outbound_distance_km?: number | null
  facility_cost?: number | null
  inbound_transport_cost?: number | null
  outbound_transport_cost?: number | null
  labour_cost?: number | null
  inventory_holding_cost?: number | null
  cost_breakdown?: Array<{ category: string; amount: number }>
  warehouse_type?: string | null
  warehouse_type_label?: string | null
  solver_used?: string | null
  is_within_facility_budget?: boolean | null
}

export interface OptimizeRequest {
  max_hubs: number
  min_separation_km: number
  min_prob_threshold: number
  city: string
  business_type?: BusinessType
  max_monthly_rent?: number
  max_overlap_pct?: number
  delivery_radius_km?: number
  min_monthly_profit?: number
  cuisine_type?: string
  warehouse_type?: string
  capacity_per_warehouse?: number
  target_coverage_pct?: number
  max_delivery_hours?: number
  outbound_rate_per_unit_km?: number
}

export interface OptimizeResponse {
  selected_hubs: string[]
  hub_details: HubDetail[]
  total_score: number
  separation_constraint_met: boolean
  city: string
  business_type?: BusinessType
  eligible_cells: number
  total_cells: number
  model_used: string
  processing_time_seconds: number
  p_profit_range: [number, number]
  total_monthly_profit?: number | null
  objective_label?: string | null
  total_monthly_cost?: number | null
  avg_cost_per_delivery?: number | null
  coverage_pct?: number | null
  coverage_constraint_met?: boolean | null
  capacity_constraint_met?: boolean | null
  target_coverage_pct?: number | null
  max_delivery_hours?: number | null
  warehouse_type?: string | null
  allocation_arcs?: AllocationArc[]
  run_id?: string | null
}

export interface CityInfo {
  key: string
  name: string
  cell_count: number
  bbox: number[]
  map_center: { lat: number; lon: number }
  zoom: number
  is_real_data?: boolean
  has_srtm?: boolean
  has_viirs?: boolean
  is_model_validated?: boolean
  coverage_status?: 'full' | 'partial' | 'synthetic'
  data_notes?: string
  supported_verticals?: BusinessType[]
}

export interface CityListResponse {
  cities: CityInfo[]
}

export interface VerticalInfo {
  key: BusinessType
  display_name: string
  short_name: string
  tagline: string
  description: string
  icon: string
  accent: string
  status: 'active' | 'planned'
  milestone: string
  optimizer_objective: string
  optimizer_label: string
  economic_model: string
  feature_count: number
  labels_are_synthetic: boolean
  default_optimizer_params: Record<string, number>
  default_economic_params: Record<string, number | string>
}

export interface VerticalListResponse {
  verticals: VerticalInfo[]
}

export interface GridCell {
  grid_id: string
  lat: number
  lon: number
}

export interface TopLocation {
  rank: number
  grid_id: string
  lat: number
  lon: number
  p_profit: number
  raw_p_profit?: number
  tiebreak_score?: number
  is_saturated_tie?: boolean
  rank_basis?: 'calibrated_probability' | 'tie_broken_by_demand_features'
  recommendation: string
  top_drivers: SHAPDriver[]
}

export interface TopLocationsResponse {
  city: string
  business_type?: BusinessType
  top_locations: TopLocation[]
  total_found: number
  saturated_ceiling_count?: number
  ranking_note?: string | null
}

export interface GeocodeResponse {
  lat: number
  lon: number
  area_name: string
  display_name: string
  address: Record<string, string>
}

export interface SystemStatus {
  status: string
  timestamp: string
  model: string
  shap_available?: boolean
  shap_status?: string
  cities_loaded: string[]
  cities_detail: Record<string, { cells: number; features: number }>
}

export interface SearchResult {
  lat: number
  lon: number
  display_name: string
  type: string
}

export interface CustomCityRequest {
  name: string
  min_lon: number
  min_lat: number
  max_lon: number
  max_lat: number
  cell_size_meters?: number
  pop_mean?: number
}

export interface ReportRequest {
  city: string
  business_type: BusinessType
  grid_ids: string[]
  format: 'csv' | 'json'
  economic_params?: EconomicParams
  solver_allocations?: HubDetail[]
  run_id?: string
}
