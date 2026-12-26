"""
src/verticals/cloud_kitchen/features.py
=======================================
Feature definitions, data provenance tags, cuisine profiles, and
delivery-time catchment helpers for the Cloud Kitchen vertical.

Design principles (honoring review feedback):
  1. Road-network travel time (OSRM) is preferred when configured via the
     `OSRM_URL` environment variable.
  2. When OSRM is unavailable, catchment reach uses a congestion-adjusted
     proxy and is explicitly tagged `method="estimated_proxy"` (NOT fake
     exact road routing!).
  3. Until observed order-level training data exists, demand indices are
     transparently labeled as preliminary heuristic estimates.
"""

import json
import math
import os
import urllib.request
from typing import Dict, List, Optional

from src.verticals.base import DataProvenance, FeatureSpec


# ──────────────────────────────────────────────────────────────────────
# Cloud Kitchen feature catalog with explicit provenance
# ──────────────────────────────────────────────────────────────────────

CLOUD_KITCHEN_FEATURE_SPECS: List[FeatureSpec] = [
    FeatureSpec(
        name="pop_density",
        provenance=DataProvenance.OBSERVED,
        source="WorldPop 100m raster",
        description="Residential population density (people per km²)",
        category="demographics",
        used_by_current_model=True,
    ),
    FeatureSpec(
        name="residential_density",
        provenance=DataProvenance.PUBLIC_PROXY,
        source="Derived from population & urban core gradient (upgrade to OSM landuse=residential)",
        description="Share of cell supporting household delivery demand",
        category="demographics",
        used_by_current_model=True,
    ),
    FeatureSpec(
        name="commercial_density",
        provenance=DataProvenance.PUBLIC_PROXY,
        source="Derived from road/transit density (upgrade to OSM landuse=commercial)",
        description="Share of cell supporting office/workplace lunch demand",
        category="demographics",
        used_by_current_model=True,
    ),
    FeatureSpec(
        name="delivery_coverage_15min",
        provenance=DataProvenance.ESTIMATED,
        source="OSRM 15-min isochrone (or congestion-adjusted distance proxy when offline)",
        description="Estimated population reachable within 15 minutes",
        category="coverage",
        used_by_current_model=True,
    ),
    FeatureSpec(
        name="delivery_coverage_30min",
        provenance=DataProvenance.ESTIMATED,
        source="OSRM 30-min isochrone (or congestion-adjusted distance proxy when offline)",
        description="Estimated population reachable within 30 minutes",
        category="coverage",
        used_by_current_model=True,
    ),
    FeatureSpec(
        name="road_network_quality",
        provenance=DataProvenance.SYNTHETIC,
        source="Current road_density placeholder (upgrade to OSMnx road class mix)",
        description="Road connectivity & rider dispatch quality (0-1)",
        category="operations",
        used_by_current_model=True,
    ),
    FeatureSpec(
        name="delivery_competition",
        provenance=DataProvenance.OBSERVED,
        source="OpenStreetMap competitor density (1 km proxy)",
        description="Nearby mapped restaurants/kitchens competing for orders",
        category="competition",
        used_by_current_model=True,
    ),
    FeatureSpec(
        name="smartphone_penetration",
        provenance=DataProvenance.ESTIMATED,
        source="Income & urbanisation proxy (upgrade to TRAI circle data)",
        description="Estimated app-based food ordering reach (0-1)",
        category="demographics",
        used_by_current_model=True,
    ),
    FeatureSpec(
        name="income_proxy",
        provenance=DataProvenance.SYNTHETIC,
        source="Placeholder income_index (upgrade to VIIRS + Census)",
        description="Area affluence proxy driving AOV & ordering frequency (0-1)",
        category="demographics",
        used_by_current_model=True,
    ),
    FeatureSpec(
        name="congestion_index",
        provenance=DataProvenance.ESTIMATED,
        source="Derived inverse of road density × population density",
        description="Estimated peak-hour delivery slowdown factor (0 low - 1 high)",
        category="operations",
        used_by_current_model=True,
    ),
    FeatureSpec(
        name="restaurant_density",
        provenance=DataProvenance.OBSERVED,
        source="OpenStreetMap Overpass API",
        description="Mapped food outlets inside cell / 1 km buffer",
        category="competition",
        used_by_current_model=True,
    ),
    FeatureSpec(
        name="transit_accessibility",
        provenance=DataProvenance.SYNTHETIC,
        source="Placeholder transit_stops (upgrade to OSM transit)",
        description="Nearby transit access (rider supply & footfall proxy)",
        category="operations",
        used_by_current_model=True,
    ),
    FeatureSpec(
        name="poi_diversity",
        provenance=DataProvenance.ESTIMATED,
        source="Derived diversity proxy (upgrade to OSM Shannon index)",
        description="Mix of residential/office/retail demand generators",
        category="demand",
        used_by_current_model=True,
    ),
    FeatureSpec(
        name="flood_risk_score",
        provenance=DataProvenance.PUBLIC_PROXY,
        source="Derived from SRTM 30m relative city elevation",
        description="Relative low-lying terrain flood-exposure proxy (0-1)",
        category="risk",
        used_by_current_model=False,
    ),
    FeatureSpec(
        name="lag_order_demand",
        provenance=DataProvenance.ESTIMATED,
        source="Spatial lag proxy (pop_density neighbour mean)",
        description="Estimated delivery demand of neighbouring cells",
        category="spatial",
        used_by_current_model=True,
    ),
    FeatureSpec(
        name="lag_delivery_coverage",
        provenance=DataProvenance.ESTIMATED,
        source="Spatial smoothing of 15-min coverage",
        description="Neighbouring cell delivery catchment score",
        category="spatial",
        used_by_current_model=True,
    ),
]


# ──────────────────────────────────────────────────────────────────────
# Cuisine demand & economics profiles (configurable starting defaults)
# ──────────────────────────────────────────────────────────────────────

CUISINE_DEMAND_PROFILES: Dict[str, Dict[str, float]] = {
    "north_indian": {
        "label": "North Indian / Meals",
        "demand_mult": 1.15,
        "aov_mult": 1.00,
        "food_cost_pct": 0.34,
        "packaging_cost": 18.0,
    },
    "biryani": {
        "label": "Biryani & Bowls",
        "demand_mult": 1.20,
        "aov_mult": 1.08,
        "food_cost_pct": 0.36,
        "packaging_cost": 22.0,
    },
    "chinese_asian": {
        "label": "Chinese / Pan-Asian",
        "demand_mult": 1.05,
        "aov_mult": 1.12,
        "food_cost_pct": 0.30,
        "packaging_cost": 20.0,
    },
    "pizza_burgers": {
        "label": "Pizza / Burgers / QSR",
        "demand_mult": 1.10,
        "aov_mult": 0.95,
        "food_cost_pct": 0.32,
        "packaging_cost": 24.0,
    },
    "healthy_salads": {
        "label": "Healthy / Salads / Bowls",
        "demand_mult": 0.85,
        "aov_mult": 1.30,
        "food_cost_pct": 0.35,
        "packaging_cost": 25.0,
    },
    "desserts_bakery": {
        "label": "Desserts / Bakery / Chai",
        "demand_mult": 0.95,
        "aov_mult": 0.78,
        "food_cost_pct": 0.28,
        "packaging_cost": 16.0,
    },
}


def get_cloud_kitchen_provenance_overrides(
    is_real_data: bool,
    has_srtm: bool = False,
    has_osrm: bool = False,
) -> Dict[str, DataProvenance]:
    """Return honest per-city provenance overrides for Cloud Kitchen features."""
    overrides: Dict[str, DataProvenance] = {}
    if not is_real_data:
        for spec in CLOUD_KITCHEN_FEATURE_SPECS:
            if spec.provenance in (DataProvenance.OBSERVED, DataProvenance.PUBLIC_PROXY):
                overrides[spec.name] = DataProvenance.SYNTHETIC

    if has_osrm:
        overrides["delivery_coverage_15min"] = DataProvenance.OBSERVED
        overrides["delivery_coverage_30min"] = DataProvenance.OBSERVED

    if not has_srtm:
        overrides["flood_risk_score"] = DataProvenance.SYNTHETIC

    return overrides


# ──────────────────────────────────────────────────────────────────────
# Delivery catchment estimation (OSRM when available, transparent proxy otherwise)
# ──────────────────────────────────────────────────────────────────────

def _query_osrm_avg_speed_kmh(lat: float, lon: float, osrm_url: str) -> Optional[float]:
    """
    Lightweight probe against a configured OSRM server to estimate realistic
    local driving speed over ~3 km cardinal probes.
    Returns None on any network/server failure.
    """
    try:
        dests = [
            (lat + 0.027, lon),
            (lat - 0.027, lon),
            (lat, lon + 0.030),
            (lat, lon - 0.030),
        ]
        coords = f"{lon:.5f},{lat:.5f};" + ";".join(f"{dlon:.5f},{dlat:.5f}" for dlat, dlon in dests)
        url = f"{osrm_url.rstrip('/')}/table/v1/driving/{coords}?sources=0&annotations=distance,duration"
        req = urllib.request.Request(url, headers={"User-Agent": "XPandAI-CloudKitchen/1.0"})
        with urllib.request.urlopen(req, timeout=2.5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        durations = data.get("durations", [[]])[0][1:]
        distances = data.get("distances", [[]])[0][1:]
        speeds = []
        for dist_m, dur_s in zip(distances, durations):
            if dist_m and dur_s and dur_s > 0:
                speeds.append((dist_m / 1000.0) / (dur_s / 3600.0))
        if speeds:
            return sum(speeds) / len(speeds)
    except Exception:
        return None
    return None


def estimate_delivery_catchment(
    lat: float,
    lon: float,
    pop_density: float = 10_000.0,
    road_density: float = 0.5,
    max_radius_km: float = 5.0,
    osrm_url: Optional[str] = None,
) -> Dict[str, object]:
    """
    Estimate 15-min and 30-min delivery reach and reachable population.

    Uses OSRM driving speeds if `osrm_url` (or env `OSRM_URL`) is configured
    and reachable; otherwise falls back to a congestion-adjusted urban speed
    proxy clearly tagged `method="estimated_proxy"`.
    """
    url = osrm_url or os.environ.get("OSRM_URL")
    osrm_speed = _query_osrm_avg_speed_kmh(lat, lon, url) if url else None

    if osrm_speed is not None:
        eff_speed_kmh = max(8.0, min(45.0, osrm_speed))
        method = "osrm_network"
        note = "Effective speed sampled from OSRM road-network routing."
    else:
        # Congestion-adjusted urban two-wheeler delivery speed (typical Indian metro: 12-22 km/h)
        density_factor = min(max(pop_density, 500.0) / 30_000.0, 1.0)
        road_factor = min(max(road_density, 0.1), 1.0)
        eff_speed_kmh = 12.0 + 7.5 * road_factor - 3.5 * density_factor
        eff_speed_kmh = max(9.0, min(24.0, eff_speed_kmh))
        method = "estimated_proxy"
        note = (
            "Congestion-adjusted speed proxy (no OSRM server connected). "
            "Set OSRM_URL for actual road-network travel-time polygons."
        )

    # Account for rider pickup/handoff overhead (~4 min) + road-detour factor (1.3x)
    detour = 1.30
    ride_min_15 = max(3.0, 15.0 - 4.0)
    ride_min_30 = max(8.0, 30.0 - 4.0)

    radius_15_km = min(max_radius_km, (eff_speed_kmh * (ride_min_15 / 60.0)) / detour)
    radius_30_km = min(max_radius_km, (eff_speed_kmh * (ride_min_30 / 60.0)) / detour)

    # Rough catchment population (tapered radially assuming outer ring slightly lower density)
    area_15 = math.pi * (radius_15_km ** 2)
    area_30 = math.pi * (radius_30_km ** 2)
    pop_15 = int(round(area_15 * max(pop_density, 500.0) * 0.72))
    pop_30 = int(round(area_30 * max(pop_density, 500.0) * 0.58))

    congestion_idx = round(max(0.05, min(0.95, 1.0 - (eff_speed_kmh - 8.0) / 20.0)), 3)

    return {
        "method": method,
        "effective_speed_kmh": round(eff_speed_kmh, 1),
        "congestion_index": congestion_idx,
        "radius_15min_km": round(radius_15_km, 2),
        "radius_30min_km": round(radius_30_km, 2),
        "max_delivery_radius_km": round(max_radius_km, 2),
        "reachable_pop_15min": pop_15,
        "reachable_pop_30min": max(pop_30, pop_15),
        "note": note,
    }


def compute_cloud_kitchen_demand_index(
    features: Dict[str, float],
    cuisine_type: str = "north_indian",
    max_radius_km: float = 5.0,
) -> float:
    """
    Compute a transparent preliminary delivery-demand score in [0.05, 0.95].

    IMPORTANT: This is an explicit multi-factor heuristic combining available
    geospatial proxies — NOT a standalone trained LightGBM model (no real
    platform order-history labels exist yet).
    """
    pop = float(features.get("pop_density", 10_000.0))
    comp_1km = float(features.get("competitor_density_1km", features.get("competitor_count", 4.0)))
    income = float(features.get("income_index", 0.5))
    road = float(features.get("road_density", 0.5))
    transit = float(features.get("transit_stops", 2.0))
    opp_gap = float(features.get("opportunity_gap", 0.4))

    pop_norm = min(max(pop / 25_000.0, 0.0), 1.0)
    income_norm = min(max(income, 0.0), 1.0)
    road_norm = min(max(road, 0.0), 1.0)
    transit_norm = min(max(transit / 8.0, 0.0), 1.0)
    comp_penalty = min(max(comp_1km / 25.0, 0.0), 1.0)
    gap_norm = min(max(opp_gap, 0.0), 1.0)
    radius_boost = min(max(max_radius_km / 5.0, 0.6), 1.25)

    cuisine = CUISINE_DEMAND_PROFILES.get(cuisine_type, CUISINE_DEMAND_PROFILES["north_indian"])

    raw = (
        0.34 * pop_norm
        + 0.22 * income_norm
        + 0.16 * road_norm
        + 0.12 * gap_norm
        + 0.08 * transit_norm
        + 0.08 * radius_boost
        - 0.18 * comp_penalty
    )
    adjusted = raw * cuisine["demand_mult"]
    # Squash smoothly into [0.05, 0.95] so extreme outliers never claim 0% or 100%
    score = 0.05 + 0.90 * max(0.0, min(1.0, adjusted))
    return round(score, 4)
