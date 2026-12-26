"""
src/verticals/warehouse/economics.py
====================================
Total Logistics Cost model for Warehouses & Delivery Hubs.

Core equation (all terms monthly INR):
  Total Cost =
      Facility Cost    (rent + utilities + maintenance + refrigeration)
    + Inbound Cost     (daily_volume * operating_days * inbound_distance_km * inbound_rate)
    + Outbound Cost    (daily_volume * operating_days * outbound_distance_km * outbound_rate)
    + Labour Cost      (staff_count * avg_monthly_wage)
    + Inventory Cost   (avg_inventory_value * annual_holding_rate / 12)

Cheap rent alone never wins if it spikes inbound/outbound transport costs.
"""

from dataclasses import dataclass, asdict
from typing import Any, Dict, Optional

from src.verticals.warehouse.features import get_warehouse_subtype


TIER_1_CITIES = {"delhi", "mumbai", "bangalore"}


@dataclass
class WarehouseEconomicInputs:
    """User-editable assumptions for a Warehouse / Delivery Hub."""
    warehouse_type: str = "last_mile"
    facility_sqft: int = 8_000
    rent_per_sqft: float = 48.0
    utilities_monthly: float = 55_000.0
    maintenance_monthly: float = 35_000.0
    refrigeration_power_monthly: float = 0.0
    staff_count: int = 22
    avg_monthly_wage: float = 18_500.0
    operating_days_per_month: int = 30
    daily_shipment_volume: int = 3_000
    capacity_units_per_day: int = 4_500
    inbound_distance_km: float = 18.0
    inbound_cost_per_unit_km: float = 0.45
    outbound_avg_distance_km: float = 4.5
    outbound_cost_per_unit_km: float = 1.65
    avg_inventory_value: float = 4_000_000.0
    annual_holding_rate: float = 0.16
    target_coverage_pct: float = 0.85
    max_delivery_hours: float = 2.0
    monthly_facility_budget: float = 800_000.0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def estimate_default_warehouse_inputs(
    city_key: str,
    features: Optional[Dict[str, float]] = None,
    warehouse_type: str = "last_mile",
) -> WarehouseEconomicInputs:
    """Build city-tier and sub-type aware default cost assumptions."""
    feats = features or {}
    sub = get_warehouse_subtype(warehouse_type)
    is_t1 = city_key.lower().strip() in TIER_1_CITIES

    base_rent = sub["base_rent_per_sqft_t1"] if is_t1 else sub["base_rent_per_sqft_t2"]
    base_wage = sub["default_wage"] if is_t1 else round((sub["default_wage"] * 0.78) / 500.0) * 500.0
    income_idx = float(feats.get("income_index", 0.5))
    pop_density = float(feats.get("pop_density", 10_000.0))

    # Central / affluent zones command significantly higher industrial rent
    rent_mult = 0.72 + 0.55 * min(max(income_idx, 0.0), 1.0) + 0.25 * min(pop_density / 25_000.0, 1.0)
    rent_per_sqft = round(base_rent * rent_mult, 1)

    wh_dist = float(feats.get("warehouse_proximity_km", 8.0))
    inbound_km = round(max(6.0, min(60.0, 10.0 + wh_dist * 1.4)), 1)
    outbound_km = round(max(2.0, min(25.0, 3.0 + (0.0 if warehouse_type == "last_mile" else 4.0) + max(0.0, 1.0 - pop_density / 20_000.0) * 5.0)), 1)

    budget_default = (
        950_000.0 if warehouse_type == "last_mile"
        else 1_800_000.0 if warehouse_type == "regional_dc"
        else 1_600_000.0
    )

    return WarehouseEconomicInputs(
        warehouse_type=sub["key"],
        facility_sqft=sub["default_sqft"],
        rent_per_sqft=rent_per_sqft,
        utilities_monthly=55_000.0 if sub["key"] == "last_mile" else 110_000.0 if sub["key"] == "regional_dc" else 90_000.0,
        maintenance_monthly=35_000.0 if sub["key"] == "last_mile" else 85_000.0,
        refrigeration_power_monthly=sub["default_refrigeration_mo"],
        staff_count=sub["default_staff"],
        avg_monthly_wage=base_wage,
        daily_shipment_volume=sub["default_daily_volume"],
        capacity_units_per_day=sub["default_capacity_day"],
        inbound_distance_km=inbound_km,
        inbound_cost_per_unit_km=sub["inbound_rate_per_unit_km"],
        outbound_avg_distance_km=outbound_km,
        outbound_cost_per_unit_km=sub["outbound_rate_per_unit_km"],
        avg_inventory_value=sub["default_inventory_value"],
        annual_holding_rate=sub["default_holding_rate_yr"],
        max_delivery_hours=sub["default_max_hours"],
        monthly_facility_budget=budget_default,
    )


def _merge_warehouse_inputs(
    defaults: WarehouseEconomicInputs,
    overrides: Optional[Dict[str, Any]] = None,
) -> WarehouseEconomicInputs:
    if not overrides:
        return defaults
    data = defaults.to_dict()
    for field_name in data:
        if field_name in overrides and overrides[field_name] is not None:
            data[field_name] = overrides[field_name]
    return WarehouseEconomicInputs(**data)


def calculate_warehouse_cost_model(
    city_key: str = "delhi",
    features: Optional[Dict[str, float]] = None,
    warehouse_type: Optional[str] = None,
    assigned_daily_volume: Optional[float] = None,
    avg_outbound_distance_km: Optional[float] = None,
    user_overrides: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Compute monthly Total Logistics Cost breakdown for a warehouse site.

    When called by the Facility Location-Allocation optimizer, pass
    `assigned_daily_volume` and `avg_outbound_distance_km` from the exact
    demand allocation matrix `x_{ij}`.
    """
    wtype = (
        warehouse_type
        or (user_overrides or {}).get("warehouse_type")
        or "last_mile"
    )
    defaults = estimate_default_warehouse_inputs(city_key, features=features, warehouse_type=wtype)
    inp = _merge_warehouse_inputs(defaults, user_overrides)
    sub = get_warehouse_subtype(inp.warehouse_type)

    days = max(1, int(inp.operating_days_per_month))
    daily_vol = float(assigned_daily_volume) if assigned_daily_volume is not None else float(inp.daily_shipment_volume)
    daily_vol = max(0.0, daily_vol)
    monthly_vol = daily_vol * days

    outbound_km = float(avg_outbound_distance_km) if avg_outbound_distance_km is not None else float(inp.outbound_avg_distance_km)
    outbound_km = max(0.0, outbound_km)

    # 1. Facility cost
    monthly_rent = max(0.0, float(inp.facility_sqft)) * max(0.0, float(inp.rent_per_sqft))
    facility_cost = (
        monthly_rent
        + max(0.0, float(inp.utilities_monthly))
        + max(0.0, float(inp.maintenance_monthly))
        + max(0.0, float(inp.refrigeration_power_monthly))
    )

    # 2. Inbound transport cost
    inbound_cost = monthly_vol * max(0.0, float(inp.inbound_distance_km)) * max(0.0, float(inp.inbound_cost_per_unit_km))

    # 3. Outbound transport cost
    outbound_cost = monthly_vol * outbound_km * max(0.0, float(inp.outbound_cost_per_unit_km))

    # 4. Labour & handling cost
    labour_cost = max(0, int(inp.staff_count)) * max(0.0, float(inp.avg_monthly_wage))

    # 5. Inventory holding cost (monthly)
    inventory_cost = max(0.0, float(inp.avg_inventory_value)) * (max(0.0, float(inp.annual_holding_rate)) / 12.0)

    # Total fixed monthly facility operating cost (used as F_i in FLP)
    fixed_monthly_cost = facility_cost + labour_cost + inventory_cost
    total_monthly_cost = facility_cost + inbound_cost + outbound_cost + labour_cost + inventory_cost

    cost_per_delivery: Optional[float] = (total_monthly_cost / monthly_vol) if monthly_vol > 0 else None
    capacity_day = max(1.0, float(inp.capacity_units_per_day))
    utilization_pct = round((daily_vol / capacity_day) * 100.0, 1)

    return {
        "business_type": "warehouse",
        "warehouse_type": sub["key"],
        "warehouse_type_label": sub["label"],
        "monthly_rent": round(monthly_rent, 2),
        "facility_cost": round(facility_cost, 2),
        "inbound_transport_cost": round(inbound_cost, 2),
        "outbound_transport_cost": round(outbound_cost, 2),
        "labour_cost": round(labour_cost, 2),
        "inventory_holding_cost": round(inventory_cost, 2),
        "fixed_monthly_cost": round(fixed_monthly_cost, 2),
        "total_monthly_cost": round(total_monthly_cost, 2),
        "cost_per_delivery": round(cost_per_delivery, 2) if cost_per_delivery is not None else None,
        "daily_shipment_volume": round(daily_vol, 1),
        "monthly_shipment_volume": round(monthly_vol, 0),
        "capacity_units_per_day": int(round(capacity_day)),
        "capacity_utilization_pct": utilization_pct,
        "avg_outbound_distance_km": round(outbound_km, 2),
        "is_within_facility_budget": facility_cost <= float(inp.monthly_facility_budget),
        "cost_breakdown": [
            {"category": "Facility", "amount": round(facility_cost, 2)},
            {"category": "Inbound", "amount": round(inbound_cost, 2)},
            {"category": "Outbound", "amount": round(outbound_cost, 2)},
            {"category": "Labour", "amount": round(labour_cost, 2)},
            {"category": "Inventory", "amount": round(inventory_cost, 2)},
        ],
        "assumptions_used": inp.to_dict(),
        "is_user_configured": bool(user_overrides),
        "disclaimer": (
            "Total logistics cost combines model-estimated distances/rent with your operational assumptions "
            "(pre-tax, pre-depreciation). Replace distance proxies with OSRM routes and verified lease quotes before committing."
        ),
    }
