"""
api/schemas.py
===============
Pydantic request / response models for the X-Pand Multi-Vertical
Location Intelligence API.

Supports:
  - restaurant    (Milestone 1)
  - cloud_kitchen (Milestone 2)
  - warehouse     (Milestone 3 - registered, planned)
"""

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


# ──────────────────────────────────────────────────────────────────────
# Request models
# ──────────────────────────────────────────────────────────────────────

class LocationInput(BaseModel):
    """Single location sent by the client."""
    lat: float
    lon: float
    grid_id: Optional[str] = None


class EconomicParams(BaseModel):
    """
    User-configurable economic assumptions (all optional).
    Supports both Restaurant & Cafe and Cloud Kitchen fields cleanly.
    When omitted, city-tier starting assumptions are used and clearly labeled.
    """
    # Shared
    monthly_rent: Optional[float] = Field(default=None, ge=0)
    security_deposit_months: Optional[int] = Field(default=None, ge=0, le=36)
    operating_hours_per_day: Optional[float] = Field(default=None, gt=0, le=24)
    operating_days_per_month: Optional[int] = Field(default=None, ge=1, le=31)
    food_cost_pct: Optional[float] = Field(default=None, ge=0, le=1)
    platform_commission_pct: Optional[float] = Field(default=None, ge=0, le=1)
    staff_cost: Optional[float] = Field(default=None, ge=0)
    utilities_cost: Optional[float] = Field(default=None, ge=0)
    misc_fixed_cost: Optional[float] = Field(default=None, ge=0)
    setup_investment: Optional[float] = Field(default=None, ge=0)

    # Restaurant & Cafe specific
    seating_capacity: Optional[int] = Field(default=None, ge=0)
    avg_bill_value: Optional[float] = Field(default=None, ge=0)
    expected_daily_covers: Optional[int] = Field(default=None, ge=0)
    packaging_pct: Optional[float] = Field(default=None, ge=0, le=1)
    delivery_sales_share: Optional[float] = Field(default=None, ge=0, le=1)

    # Cloud Kitchen specific
    cuisine_type: Optional[str] = None
    max_delivery_radius_km: Optional[float] = Field(default=None, gt=0, le=20)
    avg_order_value: Optional[float] = Field(default=None, ge=0)
    expected_orders_per_day: Optional[int] = Field(default=None, ge=0)
    packaging_cost_per_order: Optional[float] = Field(default=None, ge=0)
    delivery_cost_per_order: Optional[float] = Field(default=None, ge=0)
    other_variable_per_order: Optional[float] = Field(default=None, ge=0)
    target_monthly_profit: Optional[float] = Field(default=None, ge=0)
    hourly_capacity_orders: Optional[int] = Field(default=None, ge=1)

    # Warehouse & Delivery Hub specific
    warehouse_type: Optional[str] = None
    facility_sqft: Optional[int] = Field(default=None, ge=500)
    rent_per_sqft: Optional[float] = Field(default=None, ge=0)
    utilities_monthly: Optional[float] = Field(default=None, ge=0)
    maintenance_monthly: Optional[float] = Field(default=None, ge=0)
    refrigeration_power_monthly: Optional[float] = Field(default=None, ge=0)
    staff_count: Optional[int] = Field(default=None, ge=0)
    avg_monthly_wage: Optional[float] = Field(default=None, ge=0)
    daily_shipment_volume: Optional[int] = Field(default=None, ge=0)
    capacity_units_per_day: Optional[int] = Field(default=None, ge=1)
    inbound_distance_km: Optional[float] = Field(default=None, ge=0)
    inbound_cost_per_unit_km: Optional[float] = Field(default=None, ge=0)
    outbound_avg_distance_km: Optional[float] = Field(default=None, ge=0)
    outbound_cost_per_unit_km: Optional[float] = Field(default=None, ge=0)
    avg_inventory_value: Optional[float] = Field(default=None, ge=0)
    annual_holding_rate: Optional[float] = Field(default=None, ge=0, le=1)
    target_coverage_pct: Optional[float] = Field(default=None, ge=0, le=1)
    max_delivery_hours: Optional[float] = Field(default=None, gt=0, le=72)
    monthly_facility_budget: Optional[float] = Field(default=None, ge=0)


class PredictRequest(BaseModel):
    """Body for /predict and /batch endpoints."""
    locations: List[LocationInput]
    city: str = "delhi"
    business_type: str = "restaurant"
    economic_params: Optional[EconomicParams] = None


class EconomicsRequest(BaseModel):
    """Body for POST /economics standalone financial projection calculator."""
    city: str = "delhi"
    business_type: str = "restaurant"
    grid_id: Optional[str] = None
    ml_probability: Optional[float] = Field(default=None, ge=0, le=1)
    economic_params: Optional[EconomicParams] = None


class OptimizeRequest(BaseModel):
    """Body for /optimize endpoint (supports restaurant & cloud_kitchen)."""
    max_hubs: int = 10
    min_separation_km: float = 2.0
    min_prob_threshold: float = 0.5
    city: str = "delhi"
    business_type: str = "restaurant"
    # Optional vertical-specific constraints
    max_monthly_rent: Optional[float] = Field(default=None, ge=0)
    max_overlap_pct: Optional[float] = Field(default=0.35, ge=0, le=1)
    delivery_radius_km: Optional[float] = Field(default=4.5, gt=0, le=20)
    min_monthly_profit: Optional[float] = Field(default=0.0)
    cuisine_type: Optional[str] = None
    # Warehouse FLP specific
    warehouse_type: Optional[str] = None
    capacity_per_warehouse: Optional[float] = Field(default=None, gt=0)
    target_coverage_pct: Optional[float] = Field(default=0.85, ge=0, le=1)
    max_delivery_hours: Optional[float] = Field(default=None, gt=0, le=72)
    outbound_rate_per_unit_km: Optional[float] = Field(default=None, gt=0)


# ──────────────────────────────────────────────────────────────────────
# Response models
# ──────────────────────────────────────────────────────────────────────

class SHAPDriver(BaseModel):
    """A single SHAP feature-impact pair."""
    feature: str
    impact: float


class FeatureProvenanceItem(BaseModel):
    """Provenance record for a single feature."""
    name: str
    provenance: str
    source: str
    description: str
    category: str = "general"
    used_by_current_model: bool = True


class DataProvenanceSummary(BaseModel):
    """Transparent data-confidence summary returned with predictions."""
    level: str  # "high" | "moderate" | "low"
    observed_count: int
    proxy_count: int
    estimated_count: int
    synthetic_count: int
    total_features: int
    real_or_proxy_ratio: float
    labels_are_synthetic: bool
    disclosure: str
    feature_breakdown: List[FeatureProvenanceItem] = []


class GeoContext(BaseModel):
    """Real geospatial context sampled from local rasters (e.g. SRTM .hgt)."""
    elevation_m: Optional[float] = None
    flood_risk_score: Optional[float] = None
    elevation_source: Optional[str] = None


class DeliveryCatchment(BaseModel):
    """15/30-min delivery reach for Cloud Kitchen sites."""
    method: str  # "osrm_network" | "estimated_proxy"
    effective_speed_kmh: float
    congestion_index: float
    radius_15min_km: float
    radius_30min_km: float
    max_delivery_radius_km: float
    reachable_pop_15min: int
    reachable_pop_30min: int
    note: str


class RestaurantEconomics(BaseModel):
    """Corrected Restaurant & Cafe financial projection model."""
    business_type: str = "restaurant"
    demand_index: Optional[float] = None
    monthly_covers: int
    avg_bill_value: float
    projected_monthly_revenue: float
    variable_costs: float
    food_and_packaging_cost: float
    platform_commission_cost: float
    monthly_contribution: float
    contribution_margin_ratio: float
    fixed_costs: float
    monthly_operating_cost: float
    monthly_operating_profit: float
    break_even_revenue: Optional[float] = None
    break_even_covers_per_day: Optional[float] = None
    estimated_setup_cost: float
    security_deposit: float
    total_initial_cash: float
    breakeven_months: Optional[float] = None
    payback_months: Optional[float] = None
    cash_payback_months: Optional[float] = None
    annualized_roi_pct: Optional[float] = None
    rent_to_sales_ratio: Optional[float] = None
    is_profitable_under_assumptions: bool
    assumptions_used: Dict[str, Any] = {}
    is_user_configured: bool = False
    disclaimer: str


class CloudKitchenEconomics(BaseModel):
    """Unambiguous Cloud Kitchen unit economics (zero double-counting)."""
    business_type: str = "cloud_kitchen"
    cuisine_type: str
    demand_index: Optional[float] = None
    expected_orders_per_day: int
    monthly_orders: int
    avg_order_value: float
    projected_monthly_revenue: float
    food_cost_per_order: float
    packaging_cost_per_order: float
    platform_fee_per_order: float
    delivery_cost_per_order: float
    other_variable_per_order: float
    variable_cost_per_order: float
    contribution_per_order: float
    contribution_margin_ratio: float
    variable_costs: float
    monthly_contribution: float
    fixed_costs: float
    monthly_operating_cost: float
    monthly_operating_profit: float
    breakeven_orders_per_day: Optional[float] = None
    target_monthly_profit: float
    target_profit_orders_per_day: Optional[float] = None
    meets_target_profit: bool
    daily_capacity_orders: int
    capacity_utilization_pct: float
    estimated_setup_cost: float
    security_deposit: float
    total_initial_cash: float
    payback_months: Optional[float] = None
    cash_payback_months: Optional[float] = None
    annualized_roi_pct: Optional[float] = None
    is_profitable_under_assumptions: bool
    assumptions_used: Dict[str, Any] = {}
    is_user_configured: bool = False
    disclaimer: str


class EconomicsResponse(BaseModel):
    """Wrapper returned by POST /economics."""
    city: str
    business_type: str
    grid_id: Optional[str] = None
    economics: Dict[str, Any]
    delivery_catchment: Optional[DeliveryCatchment] = None
    data_confidence: Optional[DataProvenanceSummary] = None


class PredictionResult(BaseModel):
    """Prediction output for one grid cell."""
    grid_id: str
    lat: float
    lon: float
    p_profit: float
    ci_lower: Optional[float]
    ci_upper: Optional[float]
    estimated_cost: Optional[float] = None
    recommendation: str
    shap_drivers: List[SHAPDriver]
    is_cold_start: bool
    business_type: str = "restaurant"
    economics: Optional[Dict[str, Any]] = None
    delivery_catchment: Optional[DeliveryCatchment] = None
    data_confidence: Optional[DataProvenanceSummary] = None
    geo_context: Optional[GeoContext] = None


class PredictResponse(BaseModel):
    """Wrapper returned by /predict and /batch."""
    predictions: List[PredictionResult]
    city: str = "delhi"
    business_type: str = "restaurant"
    data_confidence: Optional[DataProvenanceSummary] = None


class AllocationArc(BaseModel):
    """Demand-cluster assignment arc produced by the Warehouse FLP optimizer."""
    warehouse_id: str
    warehouse_lat: float
    warehouse_lon: float
    demand_cluster_id: str
    demand_lat: float
    demand_lon: float
    daily_demand: float
    distance_km: float
    est_hours: float
    within_sla: bool


class HubDetail(BaseModel):
    """Detail for a single selected hub, cloud kitchen, or warehouse."""
    grid_id: str
    lat: float
    lon: float
    p_profit: float
    recommendation: str
    monthly_operating_profit: Optional[float] = None
    delivery_radius_km: Optional[float] = None
    # Warehouse FLP specific
    total_monthly_cost: Optional[float] = None
    cost_per_delivery: Optional[float] = None
    assigned_demand_daily: Optional[float] = None
    assigned_clusters: Optional[int] = None
    utilization_pct: Optional[float] = None
    capacity_units_per_day: Optional[int] = None
    avg_outbound_distance_km: Optional[float] = None
    facility_cost: Optional[float] = None
    inbound_transport_cost: Optional[float] = None
    outbound_transport_cost: Optional[float] = None
    labour_cost: Optional[float] = None
    inventory_holding_cost: Optional[float] = None
    cost_breakdown: List[Dict[str, Any]] = []
    warehouse_type: Optional[str] = None
    warehouse_type_label: Optional[str] = None
    solver_used: Optional[str] = None
    is_within_facility_budget: Optional[bool] = None


class OptimizeResponse(BaseModel):
    """Wrapper returned by /optimize."""
    selected_hubs: List[str]
    hub_details: List[HubDetail] = []
    total_score: float
    separation_constraint_met: bool
    city: str = "delhi"
    business_type: str = "restaurant"
    eligible_cells: int = 0
    total_cells: int = 0
    model_used: str = "LightGBM + BIP Solver"
    processing_time_seconds: float = 0.0
    p_profit_range: List[float] = [0.0, 1.0]
    total_monthly_profit: Optional[float] = None
    objective_label: Optional[str] = None
    # Warehouse FLP specific
    total_monthly_cost: Optional[float] = None
    avg_cost_per_delivery: Optional[float] = None
    coverage_pct: Optional[float] = None
    coverage_constraint_met: Optional[bool] = None
    capacity_constraint_met: Optional[bool] = None
    target_coverage_pct: Optional[float] = None
    max_delivery_hours: Optional[float] = None
    warehouse_type: Optional[str] = None
    allocation_arcs: List[AllocationArc] = []
    run_id: Optional[str] = None


class CityInfo(BaseModel):
    """Info for a single city, including explicit data coverage tier."""
    key: str
    name: str
    cell_count: int
    bbox: List[float]
    map_center: dict
    zoom: float
    is_real_data: bool = False
    has_srtm: bool = False
    has_viirs: bool = False
    is_model_validated: bool = False
    coverage_status: str = "synthetic"  # "full" | "partial" | "synthetic"
    data_notes: str = ""
    supported_verticals: List[str] = ["restaurant", "cloud_kitchen", "warehouse"]


class CityListResponse(BaseModel):
    """Wrapper returned by GET /cities."""
    cities: List[CityInfo]


class VerticalInfo(BaseModel):
    """Metadata for a single business vertical."""
    key: str
    display_name: str
    short_name: str
    tagline: str
    description: str
    icon: str
    accent: str
    status: str  # "active" | "planned"
    milestone: str
    optimizer_objective: str
    optimizer_label: str
    economic_model: str
    feature_count: int
    labels_are_synthetic: bool
    default_optimizer_params: Dict[str, Any] = {}
    default_economic_params: Dict[str, Any] = {}


class VerticalListResponse(BaseModel):
    """Wrapper returned by GET /verticals."""
    verticals: List[VerticalInfo]


class CustomCityRequest(BaseModel):
    """Body for POST /cities/custom (user-defined bounding box)."""
    name: str = Field(..., min_length=2, max_length=60)
    min_lon: float = Field(..., ge=60.0, le=100.0)
    min_lat: float = Field(..., ge=5.0, le=40.0)
    max_lon: float = Field(..., ge=60.0, le=100.0)
    max_lat: float = Field(..., ge=5.0, le=40.0)
    cell_size_meters: int = Field(default=500, ge=250, le=2000)
    pop_mean: float = Field(default=9000.0, ge=500, le=80000)


class ReportRequest(BaseModel):
    """Body for POST /report (export single cell or side-by-side comparison)."""
    city: str = "delhi"
    business_type: str = "restaurant"
    grid_ids: List[str] = Field(..., min_length=1, max_length=10)
    format: str = Field(default="csv", pattern="^(csv|json)$")
    economic_params: Optional[EconomicParams] = None
    solver_allocations: Optional[List[HubDetail]] = None
    run_id: Optional[str] = None
