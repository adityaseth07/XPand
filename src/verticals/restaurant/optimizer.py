"""
src/verticals/restaurant/optimizer.py
=====================================
Restaurant & Cafe site-selection optimizer wrapping the existing BIP solver.

Adds an optional `max_monthly_rent` filter while staying fully compatible
with `src.bip_optimizer.run_bip`.
"""

from typing import List, Optional, Tuple


def optimize_restaurants(
    gdf,
    prob_col: str = "p_profit",
    max_hubs: int = 10,
    min_separation_km: float = 2.0,
    min_prob_threshold: float = 0.5,
    max_monthly_rent: Optional[float] = None,
    rent_col: str = "estimated_rent",
) -> Tuple[List[str], float]:
    """
    Select optimal restaurant / cafe sites using Binary Integer Programming.

    Optionally filters candidate cells to those with estimated monthly rent
    <= `max_monthly_rent` when `rent_col` is present.
    """
    from src.bip_optimizer import run_bip

    candidates = gdf
    if max_monthly_rent is not None and rent_col in gdf.columns:
        candidates = gdf[gdf[rent_col] <= max_monthly_rent].copy()

    return run_bip(
        gdf=candidates,
        prob_col=prob_col,
        max_hubs=max_hubs,
        min_separation_km=min_separation_km,
        min_prob_threshold=min_prob_threshold,
    )
