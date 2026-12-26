"""
src/verticals/warehouse/__init__.py
===================================
Warehouse & Delivery Hub vertical package (Phase 3 / Milestone 3).
"""

from src.verticals.warehouse.features import (
    WAREHOUSE_FEATURE_SPECS,
    WAREHOUSE_SUBTYPES,
    compute_warehouse_suitability_index,
    get_warehouse_provenance_overrides,
)
from src.verticals.warehouse.economics import (
    WarehouseEconomicInputs,
    estimate_default_warehouse_inputs,
    calculate_warehouse_cost_model,
)
from src.verticals.warehouse.optimizer import (
    optimize_warehouse_network,
    aggregate_demand_clusters,
)

__all__ = [
    "WAREHOUSE_FEATURE_SPECS",
    "WAREHOUSE_SUBTYPES",
    "compute_warehouse_suitability_index",
    "get_warehouse_provenance_overrides",
    "WarehouseEconomicInputs",
    "estimate_default_warehouse_inputs",
    "calculate_warehouse_cost_model",
    "optimize_warehouse_network",
    "aggregate_demand_clusters",
]
