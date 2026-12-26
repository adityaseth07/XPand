"""
src/verticals/cloud_kitchen/__init__.py
=======================================
Cloud Kitchen vertical package (Phase 2 / Milestone 2).
"""

from src.verticals.cloud_kitchen.features import (
    CLOUD_KITCHEN_FEATURE_SPECS,
    CUISINE_DEMAND_PROFILES,
    estimate_delivery_catchment,
    compute_cloud_kitchen_demand_index,
    get_cloud_kitchen_provenance_overrides,
)
from src.verticals.cloud_kitchen.economics import (
    CloudKitchenEconomicInputs,
    estimate_default_kitchen_inputs,
    calculate_cloud_kitchen_economics,
)
from src.verticals.cloud_kitchen.optimizer import (
    circle_overlap_fraction,
    optimize_cloud_kitchens,
)

__all__ = [
    "CLOUD_KITCHEN_FEATURE_SPECS",
    "CUISINE_DEMAND_PROFILES",
    "estimate_delivery_catchment",
    "compute_cloud_kitchen_demand_index",
    "get_cloud_kitchen_provenance_overrides",
    "CloudKitchenEconomicInputs",
    "estimate_default_kitchen_inputs",
    "calculate_cloud_kitchen_economics",
    "circle_overlap_fraction",
    "optimize_cloud_kitchens",
]
