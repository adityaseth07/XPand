"""
src/verticals/cloud_kitchen/economics.py
========================================
Unambiguous, user-configurable unit economics engine for Cloud Kitchens.

Explicitly fixes the double-counting pitfall flagged in review:
  Contribution per order =
      AOV
    - food_cost_per_order
    - packaging_cost_per_order
    - platform_fee_per_order        (AOV * platform_commission_pct)
    - delivery_cost_borne_per_order (rider/subsidy borne by the kitchen)
    - other_variable_per_order

No pre-deducted percentage margin is mixed with line-item fees.

Key equations (assuming positive contribution per order):
  Monthly Revenue            = orders_per_day * operating_days * AOV
  Monthly Contribution       = orders_per_day * operating_days * contribution_per_order
  Monthly Operating Profit   = monthly_contribution - monthly_fixed_costs
  Daily Break-even Orders    = monthly_fixed_costs / (operating_days * contribution_per_order)
  Target-Profit Orders/Day   = (monthly_fixed_costs + target_monthly_profit) / (operating_days * contribution_per_order)
  Payback Period (months)    = setup_investment / monthly_operating_profit  (None if profit <= 0)
"""

from dataclasses import dataclass, asdict
from typing import Any, Dict, Optional

from src.verticals.cloud_kitchen.features import CUISINE_DEMAND_PROFILES


TIER_1_CITIES = {"delhi", "mumbai", "bangalore"}


@dataclass
class CloudKitchenEconomicInputs:
    """User-editable assumptions for a delivery-only Cloud Kitchen."""
    cuisine_type: str = "north_indian"
    max_delivery_radius_km: float = 5.0
    operating_days_per_month: int = 30
    avg_order_value: float = 300.0
    expected_orders_per_day: int = 110
    food_cost_pct: float = 0.34                # food raw materials as % of AOV
    packaging_cost_per_order: float = 18.0     # INR per order
    platform_commission_pct: float = 0.25      # aggregator commission + payment fee %
    delivery_cost_per_order: float = 20.0      # rider/delivery subsidy borne by outlet (INR)
    other_variable_per_order: float = 5.0      # discounts/wastage/consumables per order (INR)
    monthly_rent: float = 50_000.0             # kitchen space rent
    staff_cost: float = 80_000.0               # chefs, helpers, packer
    utilities_cost: float = 30_000.0           # gas, electricity, water, internet
    misc_fixed_cost: float = 40_000.0          # marketing, SaaS/POS, cleaning, maintenance
    security_deposit_months: int = 4
    setup_investment: float = 1_200_000.0      # exhaust, equipment, cold storage, licenses
    target_monthly_profit: float = 100_000.0   # user's minimum acceptable monthly profit
    hourly_capacity_orders: int = 25           # max orders/hr kitchen can fulfil
    operating_hours_per_day: float = 12.0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def estimate_default_kitchen_inputs(
    city_key: str,
    features: Optional[Dict[str, float]] = None,
    demand_score: Optional[float] = None,
    cuisine_type: Optional[str] = None,
) -> CloudKitchenEconomicInputs:
    """Build city-tier and cuisine-aware default assumptions (editable starting points)."""
    feats = features or {}
    is_tier_1 = city_key.lower().strip() in TIER_1_CITIES

    c_key = cuisine_type if cuisine_type in CUISINE_DEMAND_PROFILES else "north_indian"
    cuisine = CUISINE_DEMAND_PROFILES[c_key]

    income_idx = float(feats.get("income_index", 0.5))
    pop_density = float(feats.get("pop_density", 10_000.0))

    base_rent = 55_000.0 if is_tier_1 else 32_000.0
    base_staff = 85_000.0 if is_tier_1 else 60_000.0
    base_setup = 1_250_000.0 if is_tier_1 else 800_000.0
    base_aov = 300.0 if is_tier_1 else 255.0

    rent_mult = 0.8 + 0.4 * min(max(income_idx, 0.0), 1.0)
    monthly_rent = round((base_rent * rent_mult) / 2_500.0) * 2_500.0

    aov_mult = (0.85 + 0.35 * min(max(income_idx, 0.0), 1.0)) * cuisine["aov_mult"]
    avg_order_value = round((base_aov * aov_mult) / 10.0) * 10.0

    # Heuristic daily order estimate clearly tagged as default assumption
    score = demand_score if demand_score is not None else 0.55
    base_orders = 80 if is_tier_1 else 60
    density_boost = min(pop_density / 20_000.0, 1.3) * 25
    signal_boost = (score - 0.5) * 90
    orders = int(max(25, min(280, round((base_orders + density_boost + signal_boost) * cuisine["demand_mult"]))))

    return CloudKitchenEconomicInputs(
        cuisine_type=c_key,
        monthly_rent=monthly_rent,
        staff_cost=base_staff,
        setup_investment=base_setup,
        avg_order_value=avg_order_value,
        expected_orders_per_day=orders,
        food_cost_pct=cuisine["food_cost_pct"],
        packaging_cost_per_order=cuisine["packaging_cost"],
    )


def _merge_kitchen_inputs(
    defaults: CloudKitchenEconomicInputs,
    overrides: Optional[Dict[str, Any]] = None,
) -> CloudKitchenEconomicInputs:
    if not overrides:
        return defaults
    data = defaults.to_dict()
    for field_name in data:
        if field_name in overrides and overrides[field_name] is not None:
            data[field_name] = overrides[field_name]
    return CloudKitchenEconomicInputs(**data)


def calculate_cloud_kitchen_economics(
    city_key: str = "delhi",
    features: Optional[Dict[str, float]] = None,
    demand_score: Optional[float] = None,
    user_overrides: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Compute unambiguous Cloud Kitchen unit economics & monthly P&L.

    Every variable cost deduction is listed explicitly per order so platform
    commission and rider/delivery costs can never be double-counted.
    """
    cuisine_override = user_overrides.get("cuisine_type") if user_overrides else None
    defaults = estimate_default_kitchen_inputs(
        city_key=city_key,
        features=features,
        demand_score=demand_score,
        cuisine_type=cuisine_override,
    )
    inp = _merge_kitchen_inputs(defaults, user_overrides)

    days = max(1, int(inp.operating_days_per_month))
    aov = max(0.0, float(inp.avg_order_value))
    orders_per_day = max(0, int(inp.expected_orders_per_day))
    food_pct = min(max(float(inp.food_cost_pct), 0.0), 1.0)
    comm_pct = min(max(float(inp.platform_commission_pct), 0.0), 1.0)

    # ── Per-order contribution (ZERO double counting) ─────────────────
    food_cost_per_order = aov * food_pct
    packaging_cost_per_order = max(0.0, float(inp.packaging_cost_per_order))
    platform_fee_per_order = aov * comm_pct
    delivery_cost_per_order = max(0.0, float(inp.delivery_cost_per_order))
    other_var_per_order = max(0.0, float(inp.other_variable_per_order))

    variable_cost_per_order = (
        food_cost_per_order
        + packaging_cost_per_order
        + platform_fee_per_order
        + delivery_cost_per_order
        + other_var_per_order
    )
    contribution_per_order = aov - variable_cost_per_order
    contribution_margin_ratio = (contribution_per_order / aov) if aov > 0 else 0.0

    # ── Monthly P&L (pre-tax, pre-depreciation, pre-financing) ────────
    monthly_orders = orders_per_day * days
    monthly_revenue = monthly_orders * aov
    monthly_variable_costs = monthly_orders * variable_cost_per_order
    monthly_contribution = monthly_orders * contribution_per_order

    fixed_costs = (
        max(0.0, float(inp.monthly_rent))
        + max(0.0, float(inp.staff_cost))
        + max(0.0, float(inp.utilities_cost))
        + max(0.0, float(inp.misc_fixed_cost))
    )
    monthly_operating_cost = monthly_variable_costs + fixed_costs
    monthly_operating_profit = monthly_contribution - fixed_costs

    # ── Break-even & target-profit order volumes ──────────────────────
    if contribution_per_order > 0:
        breakeven_orders_per_day: Optional[float] = fixed_costs / (days * contribution_per_order)
        target_profit_orders_per_day: Optional[float] = (
            (fixed_costs + max(0.0, float(inp.target_monthly_profit)))
            / (days * contribution_per_order)
        )
    else:
        breakeven_orders_per_day = None
        target_profit_orders_per_day = None

    # ── Capacity check ────────────────────────────────────────────────
    daily_capacity = max(1, int(round(max(1.0, float(inp.hourly_capacity_orders)) * max(1.0, float(inp.operating_hours_per_day)))))
    capacity_utilization_pct = round((orders_per_day / daily_capacity) * 100.0, 1)

    # ── Investment & payback (None if operating profit <= 0) ──────────
    security_deposit = max(0.0, float(inp.monthly_rent)) * max(0, int(inp.security_deposit_months))
    total_initial_cash = max(0.0, float(inp.setup_investment)) + security_deposit
    if monthly_operating_profit > 0 and inp.setup_investment > 0:
        payback_months: Optional[float] = round(inp.setup_investment / monthly_operating_profit, 1)
        cash_payback_months: Optional[float] = round(total_initial_cash / monthly_operating_profit, 1)
    else:
        payback_months = None
        cash_payback_months = None

    annualized_roi_pct: Optional[float] = (
        round((monthly_operating_profit * 12.0 / inp.setup_investment) * 100.0, 1)
        if inp.setup_investment > 0
        else None
    )

    demand_index = round(demand_score * 100.0, 1) if demand_score is not None else None
    meets_target = monthly_operating_profit >= max(0.0, float(inp.target_monthly_profit))

    return {
        "business_type": "cloud_kitchen",
        "cuisine_type": inp.cuisine_type,
        "demand_index": demand_index,
        "expected_orders_per_day": orders_per_day,
        "monthly_orders": monthly_orders,
        "avg_order_value": round(aov, 2),
        "projected_monthly_revenue": round(monthly_revenue, 2),
        # Explicit line-item per-order breakdown (no double-counting)
        "food_cost_per_order": round(food_cost_per_order, 2),
        "packaging_cost_per_order": round(packaging_cost_per_order, 2),
        "platform_fee_per_order": round(platform_fee_per_order, 2),
        "delivery_cost_per_order": round(delivery_cost_per_order, 2),
        "other_variable_per_order": round(other_var_per_order, 2),
        "variable_cost_per_order": round(variable_cost_per_order, 2),
        "contribution_per_order": round(contribution_per_order, 2),
        "contribution_margin_ratio": round(contribution_margin_ratio, 4),
        # Monthly totals
        "variable_costs": round(monthly_variable_costs, 2),
        "monthly_contribution": round(monthly_contribution, 2),
        "fixed_costs": round(fixed_costs, 2),
        "monthly_operating_cost": round(monthly_operating_cost, 2),
        "monthly_operating_profit": round(monthly_operating_profit, 2),
        # Break-even & targets
        "breakeven_orders_per_day": (
            round(breakeven_orders_per_day, 1) if breakeven_orders_per_day is not None else None
        ),
        "target_monthly_profit": round(float(inp.target_monthly_profit), 2),
        "target_profit_orders_per_day": (
            round(target_profit_orders_per_day, 1) if target_profit_orders_per_day is not None else None
        ),
        "meets_target_profit": meets_target,
        # Capacity
        "daily_capacity_orders": daily_capacity,
        "capacity_utilization_pct": capacity_utilization_pct,
        # Capital & payback
        "estimated_setup_cost": round(float(inp.setup_investment), 2),
        "security_deposit": round(security_deposit, 2),
        "total_initial_cash": round(total_initial_cash, 2),
        "payback_months": payback_months,
        "cash_payback_months": cash_payback_months,
        "annualized_roi_pct": annualized_roi_pct,
        "is_profitable_under_assumptions": monthly_operating_profit > 0,
        "assumptions_used": inp.to_dict(),
        "is_user_configured": bool(user_overrides),
        "disclaimer": (
            "Unit economics combine your assumptions with a preliminary delivery-demand heuristic "
            "(pre-tax, pre-depreciation, pre-financing). Calibrate with real order history when available."
        ),
    }
