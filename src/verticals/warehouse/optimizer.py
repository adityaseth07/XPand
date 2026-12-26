"""
src/verticals/warehouse/optimizer.py
====================================
Proper Min-Cost Facility Location-Allocation Problem (FLP) optimizer
for Warehouses & Delivery Hubs.

Mathematical formulation (all 5 Total Logistics Cost components included):
  Decision variables:
    y_i   in {0, 1}   1 if warehouse opens at candidate site i
    x_ij  in {0, 1}   1 if demand cluster j is assigned to warehouse i

  Objective (all terms monthly INR):
    min  SUM_i  F_i * y_i  +  SUM_i SUM_j  ((c_out_ij + c_in_i) * D_j_monthly) * x_ij

  where:
    F_i      = facility_cost + labour_cost + inventory_holding_cost
    c_in_i   = inbound_distance_km_i * inbound_rate_per_unit_km
    c_out_ij = road_distance_km_ij * outbound_rate_per_unit_km

  This guarantees exact consistency with `calculate_warehouse_cost_model`:
    total_monthly_cost == facility + inbound + outbound + labour + inventory

  Constraints:
    SUM_i x_ij = 1                          for all j  (unique assignment — zero double-counting!)
    x_ij <= y_i                             for all i, j
    SUM_j D_j_daily * x_ij <= K_i * y_i     for all i  (capacity constraint)
    SUM_i y_i <= max_warehouses                        (facility count limit)
    (Optional) SUM_{i,j: t_ij <= T_max} D_j * x_ij >= target_coverage_pct * SUM_j D_j
"""

import math
import time
from typing import Dict, List, Optional, Tuple

from src.verticals.warehouse.features import get_warehouse_subtype


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    R = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    return 2.0 * R * math.asin(math.sqrt(min(1.0, max(0.0, a))))


def aggregate_demand_clusters(
    demand_points: List[Dict],
    max_clusters: int = 48,
) -> List[Dict]:
    """Bin grid cells into spatially uniform demand clusters with exact summed demand."""
    if len(demand_points) <= max_clusters:
        return [
            {
                "cluster_id": str(p.get("grid_id", idx)),
                "lat": float(p["lat"]),
                "lon": float(p["lon"]),
                "daily_demand": max(0.0, float(p["daily_demand"])),
            }
            for idx, p in enumerate(demand_points)
            if float(p["daily_demand"]) > 0
        ]

    lats = [float(p["lat"]) for p in demand_points]
    lons = [float(p["lon"]) for p in demand_points]
    min_lat, max_lat = min(lats), max(lats)
    min_lon, max_lon = min(lons), max(lons)
    span_lat = max(max_lat - min_lat, 1e-6)
    span_lon = max(max_lon - min_lon, 1e-6)

    n_side = max(2, int(round(math.sqrt(max_clusters))))
    buckets: Dict[Tuple[int, int], List[Dict]] = {}
    for p in demand_points:
        d = max(0.0, float(p["daily_demand"]))
        if d <= 0:
            continue
        ri = min(n_side - 1, int(((float(p["lat"]) - min_lat) / span_lat) * n_side))
        ci = min(n_side - 1, int(((float(p["lon"]) - min_lon) / span_lon) * n_side))
        buckets.setdefault((ri, ci), []).append(p)

    clusters: List[Dict] = []
    for (ri, ci), pts in sorted(buckets.items()):
        total_d = sum(max(0.0, float(p["daily_demand"])) for p in pts)
        if total_d <= 0:
            continue
        w_lat = sum(float(p["lat"]) * max(0.0, float(p["daily_demand"])) for p in pts) / total_d
        w_lon = sum(float(p["lon"]) * max(0.0, float(p["daily_demand"])) for p in pts) / total_d
        clusters.append({
            "cluster_id": f"D_{ri}_{ci}",
            "lat": round(w_lat, 6),
            "lon": round(w_lon, 6),
            "daily_demand": total_d,
        })
    return clusters


def _select_diverse_candidates(
    candidates: List[Dict],
    max_candidates: int = 30,
) -> List[Dict]:
    if len(candidates) <= max_candidates:
        return list(candidates)

    ordered = sorted(
        candidates,
        key=lambda c: (-float(c.get("suitability", 0.5)), float(c["fixed_monthly_cost"])),
    )
    selected: List[Dict] = []
    lats = [float(c["lat"]) for c in ordered]
    lons = [float(c["lon"]) for c in ordered]
    min_lat, max_lat = min(lats), max(lats)
    min_lon, max_lon = min(lons), max(lons)
    span_lat = max(max_lat - min_lat, 1e-6)
    span_lon = max(max_lon - min_lon, 1e-6)
    grid_n = max(3, int(round(math.sqrt(max_candidates))))
    seen_buckets = set()

    for c in ordered:
        bi = min(grid_n - 1, int(((float(c["lat"]) - min_lat) / span_lat) * grid_n))
        bj = min(grid_n - 1, int(((float(c["lon"]) - min_lon) / span_lon) * grid_n))
        if (bi, bj) not in seen_buckets:
            seen_buckets.add((bi, bj))
            selected.append(c)
            if len(selected) >= max_candidates:
                return selected

    selected_ids = {str(c["grid_id"]) for c in selected}
    for c in ordered:
        if len(selected) >= max_candidates:
            break
        if str(c["grid_id"]) not in selected_ids:
            selected.append(c)
            selected_ids.add(str(c["grid_id"]))
    return selected


def _build_cost_and_time_matrices(
    candidates: List[Dict],
    clusters: List[Dict],
    outbound_rate_per_unit_km: float,
    operating_days: int,
    avg_speed_kmh: float,
    detour_factor: float = 1.30,
) -> Tuple[List[List[float]], List[List[float]], List[List[float]], List[List[float]]]:
    """Return (monthly_inbound_cost[i][j], monthly_outbound_cost[i][j], dist_km[i][j], travel_hours[i][j])."""
    in_mat: List[List[float]] = []
    out_mat: List[List[float]] = []
    dist_mat: List[List[float]] = []
    time_mat: List[List[float]] = []
    for c in candidates:
        in_row, out_row, d_row, t_row = [], [], [], []
        clat, clon = float(c["lat"]), float(c["lon"])
        in_per_unit = float(c.get("inbound_cost_per_unit", 0.0))
        for cl in clusters:
            crow_km = _haversine_km(clat, clon, float(cl["lat"]), float(cl["lon"]))
            road_km = crow_km * detour_factor
            hours = road_km / max(avg_speed_kmh, 1.0)
            monthly_vol = float(cl["daily_demand"]) * operating_days
            in_row.append(monthly_vol * in_per_unit)
            out_row.append(monthly_vol * road_km * outbound_rate_per_unit_km)
            d_row.append(road_km)
            t_row.append(hours)
        in_mat.append(in_row)
        out_mat.append(out_row)
        dist_mat.append(d_row)
        time_mat.append(t_row)
    return in_mat, out_mat, dist_mat, time_mat


def _solve_flp_scipy(
    candidates: List[Dict],
    clusters: List[Dict],
    var_cost_mat: List[List[float]],
    time_mat: List[List[float]],
    max_warehouses: int,
    target_coverage_pct: float,
    max_delivery_hours: float,
    enforce_coverage: bool = True,
) -> Optional[Tuple[List[int], Dict[int, int], str]]:
    """Solve exact min-cost FLP using SciPy HiGHS MILP solver."""
    try:
        import numpy as np
        from scipy.optimize import milp, LinearConstraint, Bounds
        from scipy.sparse import lil_matrix
    except ImportError:
        return None

    n = len(candidates)
    m = len(clusters)
    n_vars = n + n * m
    total_demand = sum(float(cl["daily_demand"]) for cl in clusters)

    c_vec = np.zeros(n_vars, dtype=np.float64)
    for i, cand in enumerate(candidates):
        c_vec[i] = float(cand["fixed_monthly_cost"])
        for j in range(m):
            c_vec[n + i * m + j] = var_cost_mat[i][j]

    integrality = np.ones(n_vars, dtype=np.int8)
    bounds = Bounds(lb=np.zeros(n_vars), ub=np.ones(n_vars))

    n_cov = 1 if (enforce_coverage and target_coverage_pct > 0 and total_demand > 0) else 0
    n_rows = m + n * m + n + 1 + n_cov
    A = lil_matrix((n_rows, n_vars), dtype=np.float64)
    lb = np.full(n_rows, -np.inf, dtype=np.float64)
    ub = np.zeros(n_rows, dtype=np.float64)

    row = 0
    # 1) Unique assignment: SUM_i x_ij = 1
    for j in range(m):
        for i in range(n):
            A[row, n + i * m + j] = 1.0
        lb[row] = 1.0
        ub[row] = 1.0
        row += 1

    # 2) Linking: x_ij - y_i <= 0
    for i in range(n):
        for j in range(m):
            A[row, n + i * m + j] = 1.0
            A[row, i] = -1.0
            ub[row] = 0.0
            row += 1

    # 3) Capacity: SUM_j D_j x_ij - K_i y_i <= 0
    for i, cand in enumerate(candidates):
        cap_i = float(cand["capacity_daily"])
        A[row, i] = -cap_i
        for j, cl in enumerate(clusters):
            A[row, n + i * m + j] = float(cl["daily_demand"])
        ub[row] = 0.0
        row += 1

    # 4) Budget: SUM_i y_i <= max_warehouses
    for i in range(n):
        A[row, i] = 1.0
    ub[row] = float(max_warehouses)
    row += 1

    # 5) Explicit unique-demand service-level coverage constraint
    if n_cov:
        for i in range(n):
            for j, cl in enumerate(clusters):
                if time_mat[i][j] <= max_delivery_hours:
                    A[row, n + i * m + j] = float(cl["daily_demand"])
        lb[row] = target_coverage_pct * total_demand
        ub[row] = np.inf

    constraints = LinearConstraint(A.tocsc(), lb=lb, ub=ub)

    try:
        res = milp(
            c=c_vec,
            integrality=integrality,
            bounds=bounds,
            constraints=constraints,
            options={"time_limit": 20.0},
        )
    except Exception:
        return None

    if res.x is None or res.status not in (0, 1):
        return None

    open_idx = [i for i in range(n) if res.x[i] > 0.5]
    if not open_idx:
        return None

    assignment: Dict[int, int] = {}
    for j in range(m):
        best_i = max(open_idx, key=lambda i: float(res.x[n + i * m + j]))
        assignment[j] = best_i

    label = "SciPy HiGHS (Min-Cost FLP)" if res.status == 0 else "SciPy HiGHS (Best Feasible FLP)"
    return open_idx, assignment, label


def _solve_flp_greedy(
    candidates: List[Dict],
    clusters: List[Dict],
    var_cost_mat: List[List[float]],
    max_warehouses: int,
) -> Tuple[List[int], Dict[int, int], str]:
    """Deterministic greedy FLP fallback assigning every demand cluster uniquely."""
    n = len(candidates)
    m = len(clusters)

    def _assign(open_set: List[int]) -> Tuple[float, Dict[int, int]]:
        rem_cap = {i: float(candidates[i]["capacity_daily"]) for i in open_set}
        assign: Dict[int, int] = {}
        var_total = 0.0
        for j in sorted(range(m), key=lambda idx: float(clusters[idx]["daily_demand"]), reverse=True):
            dj = float(clusters[j]["daily_demand"])
            feasible = [i for i in open_set if rem_cap[i] >= dj]
            chosen_i = min(feasible, key=lambda i: var_cost_mat[i][j]) if feasible else min(open_set, key=lambda i: var_cost_mat[i][j])
            assign[j] = chosen_i
            rem_cap[chosen_i] -= dj
            var_total += var_cost_mat[chosen_i][j]
        fixed_total = sum(float(candidates[i]["fixed_monthly_cost"]) for i in open_set)
        return fixed_total + var_total, assign

    open_idx: List[int] = []
    best_cost = float("inf")
    best_assign: Dict[int, int] = {}
    for _ in range(min(max_warehouses, n)):
        best_next = None
        for i in range(n):
            if i in open_idx:
                continue
            cand_cost, cand_assign = _assign(open_idx + [i])
            if cand_cost < best_cost:
                best_cost = cand_cost
                best_next = i
                best_assign = cand_assign
        if best_next is None:
            break
        open_idx.append(best_next)

    if not open_idx:
        open_idx = [0]
        _, best_assign = _assign(open_idx)

    return open_idx, best_assign, "Greedy Min-Cost FLP Fallback"


def optimize_warehouse_network(
    candidates: List[Dict],
    demand_points: List[Dict],
    warehouse_type: str = "last_mile",
    max_warehouses: int = 5,
    capacity_per_warehouse: Optional[float] = None,
    target_coverage_pct: float = 0.85,
    max_delivery_hours: float = 2.0,
    outbound_rate_per_unit_km: Optional[float] = None,
    operating_days: int = 30,
    use_milp: bool = True,
) -> Dict:
    """Solve the min-cost FLP with all 5 cost components included consistently."""
    t0 = time.perf_counter()
    if max_warehouses < 1:
        raise ValueError(f"max_warehouses must be >= 1, got {max_warehouses}")
    if not candidates or not demand_points:
        return {
            "selected_hubs": [],
            "hub_details": [],
            "allocation_arcs": [],
            "total_monthly_cost": 0.0,
            "avg_cost_per_delivery": None,
            "coverage_pct": 0.0,
            "coverage_constraint_met": False,
            "capacity_constraint_met": True,
            "solver_used": "none_eligible",
            "processing_time_seconds": 0.0,
        }

    sub = get_warehouse_subtype(warehouse_type)
    speed_kmh = float(sub["avg_speed_kmh"])
    out_rate = float(outbound_rate_per_unit_km if outbound_rate_per_unit_km is not None else sub["outbound_rate_per_unit_km"])

    clusters = aggregate_demand_clusters(demand_points, max_clusters=48)
    total_daily_demand = sum(float(cl["daily_demand"]) for cl in clusters)

    pool_raw = []
    for c in candidates:
        cap = float(capacity_per_warehouse) if capacity_per_warehouse is not None else float(c.get("capacity_daily", sub["default_capacity_day"]))
        pool_raw.append({**c, "capacity_daily": max(1.0, cap)})

    pool = _select_diverse_candidates(pool_raw, max_candidates=30)
    in_mat, out_mat, dist_mat, time_mat = _build_cost_and_time_matrices(
        pool, clusters, out_rate, operating_days, speed_kmh
    )
    var_cost_mat = [
        [in_mat[i][j] + out_mat[i][j] for j in range(len(clusters))]
        for i in range(len(pool))
    ]

    solved = None
    if use_milp:
        solved = _solve_flp_scipy(
            pool, clusters, var_cost_mat, time_mat,
            max_warehouses=max_warehouses,
            target_coverage_pct=target_coverage_pct,
            max_delivery_hours=max_delivery_hours,
            enforce_coverage=True,
        )
        if solved is None:
            solved = _solve_flp_scipy(
                pool, clusters, var_cost_mat, time_mat,
                max_warehouses=max_warehouses,
                target_coverage_pct=0.0,
                max_delivery_hours=max_delivery_hours,
                enforce_coverage=False,
            )

    if solved is None:
        open_idx, assignment, solver_used = _solve_flp_greedy(pool, clusters, var_cost_mat, max_warehouses)
    else:
        open_idx, assignment, solver_used = solved

    hub_agg: Dict[int, Dict] = {
        i: {"demand_daily": 0.0, "inbound_cost": 0.0, "outbound_cost": 0.0, "clusters": 0, "dist_weighted": 0.0}
        for i in open_idx
    }
    arcs: List[Dict] = []
    covered_demand = 0.0

    for j, cl in enumerate(clusters):
        i = assignment[j]
        dj = float(cl["daily_demand"])
        dist_km = dist_mat[i][j]
        hrs = time_mat[i][j]
        within_sla = hrs <= max_delivery_hours
        if within_sla:
            covered_demand += dj

        hub_agg[i]["demand_daily"] += dj
        hub_agg[i]["inbound_cost"] += in_mat[i][j]
        hub_agg[i]["outbound_cost"] += out_mat[i][j]
        hub_agg[i]["clusters"] += 1
        hub_agg[i]["dist_weighted"] += dj * dist_km

        arcs.append({
            "warehouse_id": str(pool[i]["grid_id"]),
            "warehouse_lat": round(float(pool[i]["lat"]), 5),
            "warehouse_lon": round(float(pool[i]["lon"]), 5),
            "demand_cluster_id": str(cl["cluster_id"]),
            "demand_lat": round(float(cl["lat"]), 5),
            "demand_lon": round(float(cl["lon"]), 5),
            "daily_demand": round(dj, 1),
            "distance_km": round(dist_km, 2),
            "est_hours": round(hrs, 2),
            "within_sla": within_sla,
        })

    hub_details: List[Dict] = []
    total_monthly_cost = 0.0
    capacity_met = True

    for i in open_idx:
        cand = pool[i]
        agg = hub_agg[i]
        d_day = agg["demand_daily"]
        cap = float(cand["capacity_daily"])
        util_pct = (d_day / cap) * 100.0 if cap > 0 else 0.0
        if d_day > cap + 1e-3:
            capacity_met = False

        # Exact 5-component breakdown (sums EXACTLY to total_monthly_cost!)
        fixed_mo = float(cand["fixed_monthly_cost"])
        fac_mo = float(cand.get("facility_cost", fixed_mo * 0.50))
        lab_mo = float(cand.get("labour_cost", fixed_mo * 0.44))
        inv_mo = float(cand.get("inventory_holding_cost", max(0.0, fixed_mo - fac_mo - lab_mo)))
        in_mo = agg["inbound_cost"]
        out_mo = agg["outbound_cost"]
        tot_mo = fac_mo + lab_mo + inv_mo + in_mo + out_mo

        total_monthly_cost += tot_mo
        monthly_vol = d_day * operating_days
        cpd = (tot_mo / monthly_vol) if monthly_vol > 0 else None
        avg_out_km = (agg["dist_weighted"] / d_day) if d_day > 0 else 0.0

        hub_details.append({
            "grid_id": str(cand["grid_id"]),
            "lat": float(cand["lat"]),
            "lon": float(cand["lon"]),
            "p_profit": round(float(cand.get("suitability", 0.5)), 6),
            "recommendation": "open" if util_pct <= 100.0 else "monitor",
            "total_monthly_cost": round(tot_mo, 2),
            "cost_per_delivery": round(cpd, 2) if cpd is not None else None,
            "assigned_demand_daily": round(d_day, 1),
            "assigned_clusters": agg["clusters"],
            "utilization_pct": round(util_pct, 1),
            "capacity_units_per_day": int(round(cap)),
            "avg_outbound_distance_km": round(avg_out_km, 2),
            "facility_cost": round(fac_mo, 2),
            "inbound_transport_cost": round(in_mo, 2),
            "outbound_transport_cost": round(out_mo, 2),
            "labour_cost": round(lab_mo, 2),
            "inventory_holding_cost": round(inv_mo, 2),
            "cost_breakdown": [
                {"category": "Facility", "amount": round(fac_mo, 2)},
                {"category": "Inbound", "amount": round(in_mo, 2)},
                {"category": "Outbound", "amount": round(out_mo, 2)},
                {"category": "Labour", "amount": round(lab_mo, 2)},
                {"category": "Inventory", "amount": round(inv_mo, 2)},
            ],
            "warehouse_type": sub["key"],
            "warehouse_type_label": sub["label"],
            "solver_used": solver_used,
            "is_within_facility_budget": cand.get("is_within_facility_budget", True),
        })

    coverage_pct = (covered_demand / total_daily_demand) if total_daily_demand > 0 else 0.0
    monthly_total_vol = total_daily_demand * operating_days
    avg_cpd = (total_monthly_cost / monthly_total_vol) if monthly_total_vol > 0 else None
    elapsed = time.perf_counter() - t0

    return {
        "selected_hubs": [h["grid_id"] for h in hub_details],
        "hub_details": hub_details,
        "allocation_arcs": arcs,
        "total_monthly_cost": round(total_monthly_cost, 2),
        "avg_cost_per_delivery": round(avg_cpd, 2) if avg_cpd is not None else None,
        "coverage_pct": round(coverage_pct, 4),
        "coverage_constraint_met": coverage_pct >= target_coverage_pct - 1e-4,
        "capacity_constraint_met": capacity_met,
        "solver_used": solver_used,
        "processing_time_seconds": round(elapsed, 3),
        "candidate_pool_size": len(pool),
        "demand_clusters": len(clusters),
    }
