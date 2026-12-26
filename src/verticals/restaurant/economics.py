"""
src/verticals/restaurant/economics.py
=====================================
User-configurable Restaurant & Cafe economics engine.

Strictly separated from the ML model:
  - ML predicts a relative location signal (`p_profit` / demand potential).
  - This module combines user-editable operational & cost assumptions with
    location metadata to produce transparent financial projections.

Corrected financial definitions (per review feedback):
  - Monthly Revenue         = daily_covers * operating_days * avg_bill_value
  - Variable Costs          = revenue * (food_cost_pct + packaging_pct + delivery_commission_effective_pct)
  - Contribution            = revenue - variable_costs
  - Contribution Margin %   = contribution / revenue   (if revenue > 0)
  - Fixed Costs             = monthly_rent + staff_cost + utilities_cost + misc_fixed_cost
  - Monthly Operating Profit = contribution - fixed_costs
  - Break-even Revenue      = fixed_costs / contribution_margin_ratio  (None if CM <= 0)
  - Break-even Covers/Day   = break_even_revenue / (operating_days * avg_bill_value)
  - Payback Period (months) = setup_investment / monthly_operating_profit
                              (None when operating profit <= 0 — NO false finite payback!)
  - Annualised ROI (%)      = (monthly_operating_profit * 12 / setup_investment) * 100
"""

from dataclasses import dataclass, asdict
from typing import Any, Dict, Optional


TIER_1_CITIES = {"delhi", "mumbai", "bangalore"}


@dataclass
class RestaurantEconomicInputs:
    """User-editable assumptions for a prospective Restaurant / Cafe."""
    monthly_rent: float = 120_000.0
    security_deposit_months: int = 6
    seating_capacity: int = 40
    operating_hours_per_day: float = 12.0
    operating_days_per_month: int = 30
    avg_bill_value: float = 350.0
    expected_daily_covers: int = 120
    food_cost_pct: float = 0.35          # 35% of revenue
    packaging_pct: float = 0.04          # 4% of revenue
    delivery_sales_share: float = 0.25   # 25% of orders via delivery apps
    platform_commission_pct: float = 0.22 # 22% commission on delivery share only
    staff_cost: float = 180_000.0        # monthly salaries
    utilities_cost: float = 45_000.0     # power, water, gas, internet
    misc_fixed_cost: float = 35_000.0    # marketing, cleaning, POS, maintenance
    setup_investment: float = 2_500_000.0  # fit-out, kitchen equipment, licenses

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def estimate_default_inputs(
    city_key: str,
    features: Optional[Dict[str, float]] = None,
    ml_probability: Optional[float] = None,
) -> RestaurantEconomicInputs:
    """
    Build city-tier-aware default assumptions.

    Clearly treated as editable starting points — NOT verified property quotes.
    """
    feats = features or {}
    is_tier_1 = city_key.lower().strip() in TIER_1_CITIES

    base_rent = 150_000.0 if is_tier_1 else 80_000.0
    base_setup = 2_800_000.0 if is_tier_1 else 1_600_000.0
    base_staff = 200_000.0 if is_tier_1 else 130_000.0
    base_abv = 380.0 if is_tier_1 else 300.0

    income_idx = float(feats.get("income_index", 0.5))
    pop_density = float(feats.get("pop_density", 10_000.0))
    road_density = float(feats.get("road_density", 0.5))

    # Gentle location scaling rounded to realistic INR increments
    rent_mult = 0.75 + 0.5 * min(max(income_idx, 0.0), 1.0) + 0.2 * min(max(road_density, 0.0), 1.0)
    monthly_rent = round((base_rent * rent_mult) / 5_000.0) * 5_000.0

    setup_mult = 0.85 + 0.35 * min(max(income_idx, 0.0), 1.0) + 0.15 * min(pop_density, 30_000.0) / 30_000.0
    setup_investment = round((base_setup * setup_mult) / 50_000.0) * 50_000.0

    abv_mult = 0.8 + 0.45 * min(max(income_idx, 0.0), 1.0)
    avg_bill_value = round((base_abv * abv_mult) / 10.0) * 10.0

    # Derive a transparent starting estimate for expected daily covers (heuristic)
    # Scaled by relative population density and ML location score if supplied.
    base_covers = 95 if is_tier_1 else 75
    density_boost = min(pop_density / 15_000.0, 1.5) * 30
    signal_boost = ((ml_probability - 0.5) * 60) if ml_probability is not None else 0.0
    expected_daily_covers = int(max(30, min(350, round(base_covers + density_boost + signal_boost))))

    return RestaurantEconomicInputs(
        monthly_rent=monthly_rent,
        avg_bill_value=avg_bill_value,
        expected_daily_covers=expected_daily_covers,
        staff_cost=base_staff,
        setup_investment=setup_investment,
    )


def _merge_inputs(
    defaults: RestaurantEconomicInputs,
    overrides: Optional[Dict[str, Any]] = None,
) -> RestaurantEconomicInputs:
    """Apply user overrides onto default assumptions, ignoring None values."""
    if not overrides:
        return defaults
    data = defaults.to_dict()
    for field_name in data:
        if field_name in overrides and overrides[field_name] is not None:
            data[field_name] = overrides[field_name]
    return RestaurantEconomicInputs(**data)


def calculate_restaurant_economics(
    city_key: str = "delhi",
    features: Optional[Dict[str, float]] = None,
    ml_probability: Optional[float] = None,
    user_overrides: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Compute complete Restaurant & Cafe unit economics & financial projections.

    Returns a dictionary separating:
      - `assumptions_used`: exact inputs driving the calculation
      - `demand_index`: relative 0-100 location score from ML (NOT guaranteed sales)
      - revenue, variable costs, contribution, contribution_margin_ratio
      - fixed costs, monthly_operating_profit
      - break_even_revenue, break_even_covers_per_day
      - payback_months (None if operating profit <= 0), annualized_roi_pct
      - `disclaimer`: clear distinction between assumptions and validated data
    """
    defaults = estimate_default_inputs(city_key, features=features, ml_probability=ml_probability)
    inp = _merge_inputs(defaults, user_overrides)

    # Sanitise bounds so formulas stay mathematically sound
    days = max(1, int(inp.operating_days_per_month))
    abv = max(0.0, float(inp.avg_bill_value))
    covers = max(0, int(inp.expected_daily_covers))
    food_pct = min(max(float(inp.food_cost_pct), 0.0), 1.0)
    pkg_pct = min(max(float(inp.packaging_pct), 0.0), 1.0)
    deliv_share = min(max(float(inp.delivery_sales_share), 0.0), 1.0)
    comm_pct = min(max(float(inp.platform_commission_pct), 0.0), 1.0)

    # Core P&L (monthly, pre-tax / pre-depreciation / pre-financing)
    monthly_covers = covers * days
    projected_monthly_revenue = monthly_covers * abv

    # Platform commission applies ONLY to the delivery share of revenue (no double-counting)
    effective_commission_pct = deliv_share * comm_pct
    total_variable_cost_pct = food_pct + pkg_pct + effective_commission_pct

    food_and_packaging_cost = projected_monthly_revenue * (food_pct + pkg_pct)
    platform_commission_cost = projected_monthly_revenue * effective_commission_pct
    total_variable_costs = food_and_packaging_cost + platform_commission_cost

    monthly_contribution = projected_monthly_revenue - total_variable_costs
    contribution_margin_ratio = (
        (monthly_contribution / projected_monthly_revenue)
        if projected_monthly_revenue > 0
        else (1.0 - total_variable_cost_pct)
    )

    total_fixed_costs = (
        max(0.0, float(inp.monthly_rent))
        + max(0.0, float(inp.staff_cost))
        + max(0.0, float(inp.utilities_cost))
        + max(0.0, float(inp.misc_fixed_cost))
    )

    monthly_operating_cost = total_variable_costs + total_fixed_costs
    monthly_operating_profit = monthly_contribution - total_fixed_costs

    # Break-even (Fixed Costs / Contribution Margin Ratio)
    if contribution_margin_ratio > 0:
        break_even_revenue: Optional[float] = total_fixed_costs / contribution_margin_ratio
        break_even_covers_per_day: Optional[float] = (
            break_even_revenue / (days * abv) if abv > 0 else None
        )
    else:
        break_even_revenue = None
        break_even_covers_per_day = None

    # Security deposit is tied up capital (cash outlay), separate from fit-out CAPEX
    security_deposit = max(0.0, float(inp.monthly_rent)) * max(0, int(inp.security_deposit_months))
    total_initial_cash = max(0.0, float(inp.setup_investment)) + security_deposit

    # Payback period: ONLY finite when monthly operating profit > 0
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

    rent_to_sales_ratio = (
        round(inp.monthly_rent / projected_monthly_revenue, 4)
        if projected_monthly_revenue > 0
        else None
    )

    # Demand index reflects ML signal on a 0-100 scale (distinct from actual footfall)
    demand_index = round(ml_probability * 100.0, 1) if ml_probability is not None else None

    return {
        "business_type": "restaurant",
        "demand_index": demand_index,
        "monthly_covers": monthly_covers,
        "avg_bill_value": round(abv, 2),
        "projected_monthly_revenue": round(projected_monthly_revenue, 2),
        "variable_costs": round(total_variable_costs, 2),
        "food_and_packaging_cost": round(food_and_packaging_cost, 2),
        "platform_commission_cost": round(platform_commission_cost, 2),
        "monthly_contribution": round(monthly_contribution, 2),
        "contribution_margin_ratio": round(contribution_margin_ratio, 4),
        "fixed_costs": round(total_fixed_costs, 2),
        "monthly_operating_cost": round(monthly_operating_cost, 2),
        "monthly_operating_profit": round(monthly_operating_profit, 2),
        "break_even_revenue": round(break_even_revenue, 2) if break_even_revenue is not None else None,
        "break_even_covers_per_day": (
            round(break_even_covers_per_day, 1) if break_even_covers_per_day is not None else None
        ),
        "estimated_setup_cost": round(float(inp.setup_investment), 2),
        "security_deposit": round(security_deposit, 2),
        "total_initial_cash": round(total_initial_cash, 2),
        "breakeven_months": payback_months,          # simplified fit-out payback (backward-friendly name)
        "payback_months": payback_months,            # None if profit <= 0
        "cash_payback_months": cash_payback_months,  # includes security deposit
        "annualized_roi_pct": annualized_roi_pct,
        "rent_to_sales_ratio": rent_to_sales_ratio,
        "is_profitable_under_assumptions": monthly_operating_profit > 0,
        "assumptions_used": inp.to_dict(),
        "is_user_configured": bool(user_overrides),
        "disclaimer": (
            "Projections combine the model's location signal with your financial assumptions "
            "(pre-tax, pre-depreciation, pre-financing). Verify rent quotes and footfall locally."
        ),
    }
