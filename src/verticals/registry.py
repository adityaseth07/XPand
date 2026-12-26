"""
src/verticals/registry.py
=========================
Central registry for all X-Pand business verticals.

Status:
  - restaurant    : ACTIVE (Milestone 1) — ML location signal + provenance + editable P&L
  - cloud_kitchen : ACTIVE (Milestone 2) — delivery catchment + unambiguous contribution/order + overlap optimizer
  - warehouse     : ACTIVE (Milestone 3) — Total Logistics Cost + Min-Cost Facility Location-Allocation (FLP)
"""

from typing import Any, Dict, List

from src.verticals.base import (
    DataConfidenceReport,
    FeatureSpec,
    build_confidence_report,
)
from src.verticals.restaurant.features import (
    RESTAURANT_FEATURE_SPECS,
    get_restaurant_provenance_overrides,
)
from src.verticals.restaurant.economics import estimate_default_inputs
from src.verticals.cloud_kitchen.features import (
    CLOUD_KITCHEN_FEATURE_SPECS,
    get_cloud_kitchen_provenance_overrides,
)
from src.verticals.cloud_kitchen.economics import estimate_default_kitchen_inputs
from src.verticals.warehouse.features import (
    WAREHOUSE_FEATURE_SPECS,
    get_warehouse_provenance_overrides,
)
from src.verticals.warehouse.economics import estimate_default_warehouse_inputs


# ──────────────────────────────────────────────────────────────────────
# Registry definition
# ──────────────────────────────────────────────────────────────────────

VERTICALS: Dict[str, Dict[str, Any]] = {
    "restaurant": {
        "key": "restaurant",
        "display_name": "Restaurants & Cafes",
        "short_name": "Restaurants",
        "tagline": "Walk-in, dine-in & delivery location intelligence",
        "description": (
            "Score 500m cells using population, mapped competition, spatial context, "
            "and your own rent, bill value, and operating cost assumptions."
        ),
        "icon": "utensils",
        "accent": "#34d399",
        "status": "active",
        "milestone": "Milestone 1 (Active)",
        "optimizer_objective": "maximize_profit_probability",
        "optimizer_label": "Maximize Profitability Score",
        "economic_model": "footfall_and_unit_economics",
        "model_path": "models/lgbm_model.pkl",
        "labels_are_synthetic": True,
        "feature_specs": RESTAURANT_FEATURE_SPECS,
        "default_optimizer_params": {
            "max_hubs": 10,
            "min_separation_km": 2.0,
            "min_prob_threshold": 0.5,
        },
        "default_economic_params": estimate_default_inputs("delhi").to_dict(),
    },
    "cloud_kitchen": {
        "key": "cloud_kitchen",
        "display_name": "Cloud Kitchens",
        "short_name": "Cloud Kitchens",
        "tagline": "Delivery-only unit economics & travel-time catchments",
        "description": (
            "Models 15/30-minute delivery catchments, unambiguous contribution per order "
            "(food, packaging, platform fees & delivery), break-even orders/day, and overlap-free placement."
        ),
        "icon": "flame",
        "accent": "#fb923c",
        "status": "active",
        "milestone": "Milestone 2 (Active)",
        "optimizer_objective": "maximize_monthly_profit",
        "optimizer_label": "Maximize Monthly Operating Profit",
        "economic_model": "delivery_unit_economics",
        "model_path": "heuristic/cloud_kitchen_demand_v1",
        "labels_are_synthetic": True,
        "feature_specs": CLOUD_KITCHEN_FEATURE_SPECS,
        "default_optimizer_params": {
            "max_hubs": 10,
            "min_separation_km": 2.0,
            "min_prob_threshold": 0.4,
            "max_overlap_pct": 0.35,
            "max_delivery_radius_km": 4.5,
            "min_monthly_profit": 0.0,
        },
        "default_economic_params": estimate_default_kitchen_inputs("delhi").to_dict(),
    },
    "warehouse": {
        "key": "warehouse",
        "display_name": "Warehouses & Delivery Hubs",
        "short_name": "Warehouses",
        "tagline": "Facility location-allocation & total logistics cost",
        "description": (
            "Minimizes total network cost (facility + inbound + outbound + labour + inventory) "
            "subject to capacity and unique-demand service-level constraints (zero double-counting)."
        ),
        "icon": "warehouse",
        "accent": "#7aa2ff",
        "status": "active",
        "milestone": "Milestone 3 (Active)",
        "optimizer_objective": "minimize_total_logistics_cost",
        "optimizer_label": "Minimize Total Logistics Cost",
        "economic_model": "total_logistics_cost",
        "model_path": "flp/scipy_highs_min_cost_v1",
        "labels_are_synthetic": True,
        "feature_specs": WAREHOUSE_FEATURE_SPECS,
        "default_optimizer_params": {
            "max_hubs": 5,
            "min_separation_km": 0.0,  # No forced separation by default for warehouses
            "min_prob_threshold": 0.0,
            "target_coverage_pct": 0.85,
            "max_delivery_hours": 2.0,
        },
        "default_economic_params": estimate_default_warehouse_inputs("delhi").to_dict(),
    },
}


def get_vertical(key: str) -> Dict[str, Any]:
    """Return registry metadata for a vertical key."""
    norm = (key or "restaurant").lower().strip()
    if norm not in VERTICALS:
        raise KeyError(
            f"Unknown business_type '{key}'. Available: {list(VERTICALS.keys())}"
        )
    return VERTICALS[norm]


def list_verticals() -> List[Dict[str, Any]]:
    """Return serialisable metadata list for GET /verticals."""
    out = []
    for cfg in VERTICALS.values():
        specs: List[FeatureSpec] = cfg["feature_specs"]
        out.append({
            "key": cfg["key"],
            "display_name": cfg["display_name"],
            "short_name": cfg["short_name"],
            "tagline": cfg["tagline"],
            "description": cfg["description"],
            "icon": cfg["icon"],
            "accent": cfg["accent"],
            "status": cfg["status"],
            "milestone": cfg["milestone"],
            "optimizer_objective": cfg["optimizer_objective"],
            "optimizer_label": cfg["optimizer_label"],
            "economic_model": cfg["economic_model"],
            "feature_count": len(specs),
            "labels_are_synthetic": cfg["labels_are_synthetic"],
            "default_optimizer_params": cfg["default_optimizer_params"],
            "default_economic_params": cfg["default_economic_params"],
        })
    return out


def get_vertical_confidence(
    vertical_key: str,
    city_key: str,
    is_real_data: bool = False,
    has_srtm: bool = False,
    has_viirs: bool = False,
    has_osrm: bool = False,
    include_breakdown: bool = False,
) -> DataConfidenceReport:
    """Build a transparent DataConfidenceReport for a vertical + city pair."""
    cfg = get_vertical(vertical_key)
    specs: List[FeatureSpec] = cfg["feature_specs"]

    if cfg["key"] == "restaurant":
        active_specs = [s for s in specs if s.used_by_current_model]
        overrides = get_restaurant_provenance_overrides(
            city_key=city_key,
            is_real_data=is_real_data,
            has_srtm=has_srtm,
            has_viirs=has_viirs,
        )
        return build_confidence_report(
            feature_specs=active_specs,
            labels_are_synthetic=cfg["labels_are_synthetic"],
            override_provenance=overrides,
            include_breakdown=include_breakdown,
        )

    if cfg["key"] == "cloud_kitchen":
        active_specs = [s for s in specs if s.used_by_current_model]
        overrides = get_cloud_kitchen_provenance_overrides(
            is_real_data=is_real_data,
            has_srtm=has_srtm,
            has_osrm=has_osrm,
        )
        report = build_confidence_report(
            feature_specs=active_specs,
            labels_are_synthetic=True,
            override_provenance=overrides,
            include_breakdown=include_breakdown,
        )
        report.disclosure = report.disclosure.replace(
            "Model trained on synthetic profitability labels",
            "Preliminary delivery-demand heuristic (no trained order-history model yet)",
        )
        return report

    if cfg["key"] == "warehouse":
        active_specs = [s for s in specs if s.used_by_current_model]
        overrides = get_warehouse_provenance_overrides(
            is_real_data=is_real_data,
            has_srtm=has_srtm,
            has_viirs=has_viirs,
            has_osrm=has_osrm,
        )
        report = build_confidence_report(
            feature_specs=active_specs,
            labels_are_synthetic=True,
            override_provenance=overrides,
            include_breakdown=include_breakdown,
        )
        report.disclosure = report.disclosure.replace(
            "Model trained on synthetic profitability labels",
            "Total logistics cost & min-cost FLP optimization (proxy transport/land inputs until OSRM & real lease quotes are supplied)",
        )
        return report

    return build_confidence_report(
        feature_specs=specs,
        labels_are_synthetic=cfg["labels_are_synthetic"],
        include_breakdown=include_breakdown,
    )
