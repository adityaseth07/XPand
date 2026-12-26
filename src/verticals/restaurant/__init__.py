"""
src/verticals/restaurant/__init__.py
====================================
Restaurant & Cafe vertical package (Phase 1 / Milestone 1).
"""

from src.verticals.restaurant.features import (
    RESTAURANT_FEATURE_SPECS,
    CURRENT_MODEL_FEATURES,
    get_restaurant_provenance_overrides,
    sample_srtm_elevation,
    compute_flood_risk_from_elevation,
)
from src.verticals.restaurant.economics import (
    RestaurantEconomicInputs,
    calculate_restaurant_economics,
    estimate_default_inputs,
)
from src.verticals.restaurant.optimizer import optimize_restaurants

__all__ = [
    "RESTAURANT_FEATURE_SPECS",
    "CURRENT_MODEL_FEATURES",
    "get_restaurant_provenance_overrides",
    "sample_srtm_elevation",
    "compute_flood_risk_from_elevation",
    "RestaurantEconomicInputs",
    "calculate_restaurant_economics",
    "estimate_default_inputs",
    "optimize_restaurants",
]
