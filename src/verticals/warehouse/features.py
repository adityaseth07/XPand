"""
src/verticals/warehouse/features.py
===================================
Feature catalog, provenance tags, and sub-type suitability profiles for
Warehouses & Delivery Hubs (Milestone 3).

Honesty & provenance rules:
  - Features lacking local OSM/NHAI/CEA/OSRM extracts on disk are tagged
    `ESTIMATED` or `SYNTHETIC` — NEVER falsely marked `OBSERVED`.
  - Real `pop_density` (Delhi), `elevation_m` / `flood_risk_score` (SRTM 30m),
    and `nighttime_light_intensity` (VIIRS 2024) are reflected accurately via
    `get_warehouse_provenance_overrides`.
"""

from typing import Dict, List

from src.verticals.base import DataProvenance, FeatureSpec


# ──────────────────────────────────────────────────────────────────────
# Warehouse feature catalog with explicit provenance
# ──────────────────────────────────────────────────────────────────────

WAREHOUSE_FEATURE_SPECS: List[FeatureSpec] = [
    FeatureSpec(
        name="demand_density",
        provenance=DataProvenance.PUBLIC_PROXY,
        source="WorldPop × VIIRS / income proxy",
        description="Relative customer shipment demand density per cell",
        category="demand",
        used_by_current_model=True,
    ),
    FeatureSpec(
        name="pop_density",
        provenance=DataProvenance.OBSERVED,
        source="WorldPop 100m raster (Delhi) / synthetic (others)",
        description="Population density driving last-mile parcel demand",
        category="demand",
        used_by_current_model=True,
    ),
    FeatureSpec(
        name="road_network_quality",
        provenance=DataProvenance.SYNTHETIC,
        source="Placeholder road_density (upgrade to OSMnx road class mix)",
        description="Road connectivity & truck-access proxy (0-1)",
        category="transport",
        used_by_current_model=True,
    ),
    FeatureSpec(
        name="highway_access_km",
        provenance=DataProvenance.ESTIMATED,
        source="Distance proxy (upgrade to NHAI / OSM trunk roads + OSRM)",
        description="Estimated distance to nearest highway / freight arterial",
        category="transport",
        used_by_current_model=True,
    ),
    FeatureSpec(
        name="freight_corridor_proximity",
        provenance=DataProvenance.ESTIMATED,
        source="Urban-periphery corridor proxy (upgrade to NHAI GIS)",
        description="Estimated proximity to regional freight corridors",
        category="transport",
        used_by_current_model=True,
    ),
    FeatureSpec(
        name="rail_terminal_km",
        provenance=DataProvenance.ESTIMATED,
        source="Not yet loaded (upgrade to data.gov.in / OSM railway=station)",
        description="Distance to nearest rail freight terminal",
        category="transport",
        used_by_current_model=False,
    ),
    FeatureSpec(
        name="industrial_landuse_pct",
        provenance=DataProvenance.ESTIMATED,
        source="Periphery/low-competition proxy (upgrade to OSM landuse=industrial)",
        description="Estimated suitability for industrial/warehouse zoning",
        category="land",
        used_by_current_model=True,
    ),
    FeatureSpec(
        name="rent_efficiency",
        provenance=DataProvenance.ESTIMATED,
        source="Inverse centrality & income proxy (override with real quotes)",
        description="Relative land/rent affordability (0 costly - 1 affordable)",
        category="land",
        used_by_current_model=True,
    ),
    FeatureSpec(
        name="workforce_density",
        provenance=DataProvenance.ESTIMATED,
        source="Population proxy (upgrade to Census 2011 working-age tables)",
        description="Relative warehouse workforce availability",
        category="labour",
        used_by_current_model=True,
    ),
    FeatureSpec(
        name="electricity_reliability",
        provenance=DataProvenance.ESTIMATED,
        source="Urban-core grid proxy (upgrade to CEA district supply data)",
        description="Estimated power reliability (critical for cold storage)",
        category="utilities",
        used_by_current_model=True,
    ),
    FeatureSpec(
        name="coverage_2hr",
        provenance=DataProvenance.ESTIMATED,
        source="Road-detour speed proxy (upgrade to OSRM matrix)",
        description="% unique demand reachable within 2 hours",
        category="service",
        used_by_current_model=True,
    ),
    FeatureSpec(
        name="coverage_4hr",
        provenance=DataProvenance.ESTIMATED,
        source="Road-detour speed proxy (upgrade to OSRM matrix)",
        description="% unique demand reachable within 4 hours",
        category="service",
        used_by_current_model=True,
    ),
    FeatureSpec(
        name="elevation_m",
        provenance=DataProvenance.OBSERVED,
        source="SRTM 30m DEM (AWS Open Data)",
        description="Ground elevation above sea level in metres",
        category="risk",
        used_by_current_model=True,
    ),
    FeatureSpec(
        name="flood_risk_score",
        provenance=DataProvenance.PUBLIC_PROXY,
        source="Derived from SRTM 30m relative city elevation",
        description="Relative low-lying terrain flood-exposure proxy (0 low - 1 high)",
        category="risk",
        used_by_current_model=True,
    ),
    FeatureSpec(
        name="nighttime_light_intensity",
        provenance=DataProvenance.PUBLIC_PROXY,
        source="VIIRS VNL 2024 annual composite (india clip)",
        description="Satellite radiance proxy for urban commercial intensity",
        category="demand",
        used_by_current_model=True,
    ),
    FeatureSpec(
        name="existing_warehouse_distance",
        provenance=DataProvenance.SYNTHETIC,
        source="Placeholder warehouse_proximity_km (upgrade to OSM building=warehouse)",
        description="Distance to nearest existing hub/warehouse",
        category="supply_chain",
        used_by_current_model=True,
    ),
]


# ──────────────────────────────────────────────────────────────────────
# 3 Warehouse sub-types: distinct cost structures & suitability weights
# ──────────────────────────────────────────────────────────────────────

WAREHOUSE_SUBTYPES: Dict[str, Dict] = {
    "last_mile": {
        "key": "last_mile",
        "label": "Last-Mile Fulfilment Hub",
        "description": "Optimises urban delivery time, parcel density, and 2–4 hr reach.",
        "avg_speed_kmh": 22.0,       # urban light commercial / EV van / 2W
        "default_max_hours": 2.0,
        "default_sqft": 8_000,
        "base_rent_per_sqft_t1": 48.0,
        "base_rent_per_sqft_t2": 28.0,
        "default_staff": 22,
        "default_wage": 18_500.0,
        "default_capacity_day": 4_500,
        "default_daily_volume": 3_000,
        "outbound_rate_per_unit_km": 1.65,
        "inbound_rate_per_unit_km": 0.45,
        "default_refrigeration_mo": 0.0,
        "default_inventory_value": 4_000_000.0,
        "default_holding_rate_yr": 0.16,
        "weights": {
            "demand": 0.34,
            "road": 0.24,
            "rent_eff": 0.14,
            "labour": 0.12,
            "flood_safety": 0.10,
            "power": 0.06,
        },
    },
    "regional_dc": {
        "key": "regional_dc",
        "label": "Regional Distribution Centre",
        "description": "Optimises freight access, land cost, workforce & multi-city reach.",
        "avg_speed_kmh": 38.0,       # heavy truck / highway corridor average
        "default_max_hours": 4.0,
        "default_sqft": 35_000,
        "base_rent_per_sqft_t1": 28.0,
        "base_rent_per_sqft_t2": 18.0,
        "default_staff": 48,
        "default_wage": 17_000.0,
        "default_capacity_day": 14_000,
        "default_daily_volume": 9_500,
        "outbound_rate_per_unit_km": 0.85,
        "inbound_rate_per_unit_km": 0.35,
        "default_refrigeration_mo": 0.0,
        "default_inventory_value": 18_000_000.0,
        "default_holding_rate_yr": 0.18,
        "weights": {
            "demand": 0.18,
            "road": 0.28,
            "rent_eff": 0.26,
            "labour": 0.14,
            "flood_safety": 0.10,
            "power": 0.04,
        },
    },
    "cold_storage": {
        "key": "cold_storage",
        "label": "Cold-Storage Warehouse",
        "description": "Optimises perishable reach, power reliability & low flood risk.",
        "avg_speed_kmh": 30.0,       # refrigerated van / mid-haul
        "default_max_hours": 4.0,
        "default_sqft": 15_000,
        "base_rent_per_sqft_t1": 52.0,
        "base_rent_per_sqft_t2": 34.0,
        "default_staff": 26,
        "default_wage": 20_000.0,
        "default_capacity_day": 6_000,
        "default_daily_volume": 4_200,
        "outbound_rate_per_unit_km": 2.10,
        "inbound_rate_per_unit_km": 0.70,
        "default_refrigeration_mo": 240_000.0,
        "default_inventory_value": 12_000_000.0,
        "default_holding_rate_yr": 0.22,
        "weights": {
            "demand": 0.22,
            "road": 0.18,
            "rent_eff": 0.14,
            "labour": 0.10,
            "flood_safety": 0.16,
            "power": 0.20,
        },
    },
}


def get_warehouse_subtype(key: str) -> Dict:
    norm = (key or "last_mile").lower().strip()
    return WAREHOUSE_SUBTYPES.get(norm, WAREHOUSE_SUBTYPES["last_mile"])


def get_warehouse_provenance_overrides(
    is_real_data: bool,
    has_srtm: bool = False,
    has_viirs: bool = False,
    has_osrm: bool = False,
) -> Dict[str, DataProvenance]:
    """Return honest per-city provenance overrides for Warehouse features."""
    overrides: Dict[str, DataProvenance] = {}
    if not is_real_data:
        overrides["pop_density"] = DataProvenance.SYNTHETIC
        overrides["demand_density"] = DataProvenance.SYNTHETIC
    if not has_srtm:
        overrides["elevation_m"] = DataProvenance.SYNTHETIC
        overrides["flood_risk_score"] = DataProvenance.SYNTHETIC
    if not has_viirs:
        overrides["nighttime_light_intensity"] = DataProvenance.SYNTHETIC
    if has_osrm:
        overrides["highway_access_km"] = DataProvenance.OBSERVED
        overrides["coverage_2hr"] = DataProvenance.OBSERVED
        overrides["coverage_4hr"] = DataProvenance.OBSERVED
    return overrides


def compute_warehouse_suitability_index(
    features: Dict[str, float],
    warehouse_type: str = "last_mile",
    flood_risk_score: float = 0.5,
) -> float:
    """
    Transparent preliminary site-suitability score in [0.05, 0.95].

    Used for map heatmap screening & candidate pre-selection ONLY.
    Actual network selection is driven by the min-cost Facility
    Location-Allocation optimizer (`optimize_warehouse_network`).
    """
    sub = get_warehouse_subtype(warehouse_type)
    w = sub["weights"]

    pop = float(features.get("pop_density", 10_000.0))
    road = float(features.get("road_density", 0.5))
    income = float(features.get("income_index", 0.5))
    transit = float(features.get("transit_stops", 2.0))

    demand_norm = min(max(pop / 25_000.0, 0.0), 1.0)
    road_norm = min(max(road, 0.0), 1.0)
    # Lower centrality/income implies cheaper industrial rent (higher efficiency)
    rent_eff = 1.0 - (0.55 * min(max(income, 0.0), 1.0) + 0.45 * demand_norm * 0.6)
    rent_eff = min(max(rent_eff, 0.1), 1.0)
    labour_norm = min(max(0.6 * demand_norm + 0.4 * min(transit / 8.0, 1.0), 0.1), 1.0)
    flood_safety = 1.0 - min(max(float(flood_risk_score), 0.0), 1.0)
    power_norm = min(max(0.45 + 0.55 * road_norm, 0.1), 1.0)

    raw = (
        w["demand"] * demand_norm
        + w["road"] * road_norm
        + w["rent_eff"] * rent_eff
        + w["labour"] * labour_norm
        + w["flood_safety"] * flood_safety
        + w["power"] * power_norm
    )
    score = 0.05 + 0.90 * max(0.0, min(1.0, raw))
    return round(score, 4)
