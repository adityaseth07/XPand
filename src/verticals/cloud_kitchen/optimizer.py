"""
src/verticals/cloud_kitchen/optimizer.py
========================================
Cloud Kitchen network optimizer maximizing total expected monthly operating
profit subject to:
  1. Budget: at most `max_kitchens` sites selected.
  2. Profitability threshold: `expected_monthly_profit >= min_monthly_profit`.
  3. Cannibalization / delivery-zone overlap constraint:
     `circle_overlap_fraction(i, j, radius_km) <= max_overlap_pct`.

Solver priority (version-safe across PuLP v2/v3, PuLP v4, and Python 3.14):
  1. Exact BIP via PuLP (supports both v2/v3 `LpVariable` + `PULP_CBC_CMD`
     and v4 `prob.add_variable` + `LpSolverDefault` when a solver is present).
  2. Exact BIP via `scipy.optimize.milp` (bundled HiGHS solver — works out of
     the box on Python 3.14 without external CBC binaries).
  3. Deterministic greedy fallback enforcing the exact same overlap & profit
     constraints when neither exact solver is available.
"""

import math
from typing import Dict, List, Optional, Tuple


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    R = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    return 2.0 * R * math.asin(math.sqrt(min(1.0, max(0.0, a))))


def circle_overlap_fraction(dist_km: float, radius_km: float) -> float:
    """
    Fraction of one equal-radius delivery circle overlapped by another at
    centre-to-centre distance `dist_km`.

    Returns value in [0.0, 1.0]:
      - 1.0 when dist_km == 0 (identical zone)
      - 0.0 when dist_km >= 2 * radius_km (disjoint zones)
    """
    if radius_km <= 0:
        return 0.0
    if dist_km <= 0:
        return 1.0
    if dist_km >= 2.0 * radius_km:
        return 0.0
    r = radius_km
    d = dist_km
    arg = max(-1.0, min(1.0, d / (2.0 * r)))
    inter_area = 2.0 * (r ** 2) * math.acos(arg) - 0.5 * d * math.sqrt(max(0.0, 4.0 * r * r - d * d))
    circle_area = math.pi * r * r
    return max(0.0, min(1.0, inter_area / circle_area))


def _solve_with_pulp(
    pool: List[Dict],
    conflicts: List[Tuple[int, int]],
    max_kitchens: int,
) -> Optional[Tuple[List[str], float, str]]:
    """
    Version-safe PuLP BIP solver supporting both PuLP v2/v3 and PuLP v4+.
    Returns None cleanly if PuLP is missing or has no available solver backend.
    """
    try:
        import pulp
    except ImportError:
        return None

    n = len(pool)
    prob = pulp.LpProblem("CloudKitchen_MaxProfit", pulp.LpMaximize)

    # PuLP v4+ removed keyword args from LpVariable(...) in favour of prob.add_variable(...)
    if hasattr(prob, "add_variable"):
        x = [prob.add_variable(f"k_{i}", cat="Binary") for i in range(n)]
        is_v4 = True
    else:
        cat_val = getattr(pulp, "LpBinary", "Binary")
        x = [pulp.LpVariable(f"k_{i}", cat=cat_val) for i in range(n)]
        is_v4 = False

    prob += pulp.lpSum(float(pool[i]["monthly_profit"]) * x[i] for i in range(n))
    prob += pulp.lpSum(x) <= max_kitchens
    for i, j in conflicts:
        prob += x[i] + x[j] <= 1

    # Pick an available solver for the installed PuLP major version
    solver = None
    solver_name = "PuLP BIP"
    if hasattr(pulp, "PULP_CBC_CMD"):
        solver = pulp.PULP_CBC_CMD(msg=False, timeLimit=30)
        solver_name = "PuLP CBC (Profit BIP)"
    else:
        # PuLP v4+ API: inspect available solvers; return None if none installed
        available = []
        if hasattr(pulp, "listSolvers"):
            try:
                available = pulp.listSolvers(onlyAvailable=True)
            except Exception:
                available = []
        default_solver = getattr(pulp, "LpSolverDefault", None)
        if default_solver is not None:
            solver = default_solver
            solver_name = f"PuLP v{getattr(pulp, '__version__', '4')} ({type(default_solver).__name__})"
        elif available and hasattr(pulp, "getSolver"):
            solver = pulp.getSolver(available[0], msg=False, timeLimit=30)
            solver_name = f"PuLP {available[0]} (Profit BIP)"
        else:
            # No external solver binary bundled with this PuLP install
            return None

    try:
        solve_res = prob.solve(solver)
    except Exception:
        return None

    # Validate status cleanly across v2/v3 and v4 enums
    is_usable = False
    if is_v4:
        status_enum = getattr(pulp, "LpSolveStatus", None)
        status_val = getattr(solve_res, "status", None)
        if status_enum is not None and status_val in (
            getattr(status_enum, "Optimal", None),
            getattr(status_enum, "TimeLimit", None),
            getattr(status_enum, "GapLimit", None),
            getattr(status_enum, "SolutionLimit", None),
        ):
            is_usable = True
    else:
        if solve_res in (
            getattr(pulp, "LpStatusOptimal", 1),
            getattr(pulp, "LpStatusNotSolved", 0),
        ):
            is_usable = True

    if not is_usable:
        return None

    chosen = [pool[i] for i in range(n) if (pulp.value(x[i]) or 0.0) > 0.5]
    if not chosen:
        return None

    total_profit = sum(float(c["monthly_profit"]) for c in chosen)
    return [str(c["grid_id"]) for c in chosen], round(total_profit, 2), solver_name


def _solve_with_scipy_milp(
    pool: List[Dict],
    conflicts: List[Tuple[int, int]],
    max_kitchens: int,
) -> Optional[Tuple[List[str], float, str]]:
    """
    Exact BIP solve using SciPy's bundled HiGHS MILP solver.
    Works natively on Python 3.14 Windows without external CBC binaries.
    """
    try:
        import numpy as np
        from scipy.optimize import milp, LinearConstraint, Bounds
        from scipy.sparse import lil_matrix
    except ImportError:
        return None

    n = len(pool)
    if n == 0:
        return [], 0.0, "SciPy HiGHS (Profit BIP)"

    # Maximize profit  <=>  minimize -profit
    c = np.array([-float(item["monthly_profit"]) for item in pool], dtype=np.float64)
    integrality = np.ones(n, dtype=np.int8)  # 1 = integer, with [0, 1] bounds => binary
    bounds = Bounds(lb=np.zeros(n), ub=np.ones(n))

    n_rows = 1 + len(conflicts)
    A = lil_matrix((n_rows, n), dtype=np.float64)
    ub = np.ones(n_rows, dtype=np.float64)

    # Row 0: sum(x) <= max_kitchens
    A[0, :] = 1.0
    ub[0] = float(max_kitchens)

    # Rows 1..m: x_i + x_j <= 1 for conflicting overlapping pairs
    for row_idx, (i, j) in enumerate(conflicts, start=1):
        A[row_idx, i] = 1.0
        A[row_idx, j] = 1.0

    constraints = LinearConstraint(A.tocsc(), lb=-np.inf, ub=ub)

    try:
        res = milp(
            c=c,
            integrality=integrality,
            bounds=bounds,
            constraints=constraints,
            options={"time_limit": 15.0},
        )
    except Exception:
        return None

    if res.x is None or res.status not in (0, 1):  # 0=optimal, 1=time/iter limit with feasible x
        return None

    chosen = [pool[i] for i in range(n) if res.x[i] > 0.5]
    if not chosen:
        return None

    total_profit = sum(float(item["monthly_profit"]) for item in chosen)
    label = "SciPy HiGHS (Profit BIP)" if res.status == 0 else "SciPy HiGHS (Best Feasible BIP)"
    return [str(item["grid_id"]) for item in chosen], round(total_profit, 2), label


def optimize_cloud_kitchens(
    candidates: List[Dict],
    max_kitchens: int = 10,
    delivery_radius_km: float = 4.0,
    max_overlap_pct: float = 0.35,
    min_monthly_profit: float = 0.0,
    use_pulp: bool = True,
) -> Tuple[List[str], float, str]:
    """
    Select optimal Cloud Kitchen locations maximizing total monthly profit.

    Parameters
    ----------
    candidates : list of dict
        Each dict must contain `grid_id`, `lat`, `lon`, `monthly_profit`.
    max_kitchens : int
        Maximum number of kitchens to open.
    delivery_radius_km : float
        Delivery catchment radius per kitchen.
    max_overlap_pct : float
        Maximum allowed fractional overlap (0.0 - 1.0) between any two
        selected kitchens' delivery zones.
    min_monthly_profit : float
        Minimum monthly operating profit required for a cell to be eligible.
    use_pulp : bool
        Attempt exact BIP solve (PuLP, then SciPy HiGHS) before greedy fallback.

    Returns
    -------
    (selected_grid_ids, total_monthly_profit, solver_used)
    """
    if max_kitchens < 1:
        raise ValueError(f"max_kitchens must be >= 1, got {max_kitchens}")

    max_ov = max(0.0, min(1.0, float(max_overlap_pct)))

    eligible = [c for c in candidates if float(c["monthly_profit"]) >= float(min_monthly_profit)]
    eligible.sort(key=lambda c: float(c["monthly_profit"]), reverse=True)
    if not eligible:
        return [], 0.0, "none_eligible"

    # Cap BIP candidate pool for responsive interactive solving
    import time as _time
    t_prep = _time.perf_counter()
    pool = eligible[:200]

    # Precompute conflicting pairs exceeding allowed delivery overlap
    conflicts: List[Tuple[int, int]] = []
    n = len(pool)
    for i in range(n):
        lat1, lon1 = float(pool[i]["lat"]), float(pool[i]["lon"])
        for j in range(i + 1, n):
            lat2, lon2 = float(pool[j]["lat"]), float(pool[j]["lon"])
            dist = _haversine_km(lat1, lon1, lat2, lon2)
            if dist < 2.0 * delivery_radius_km and circle_overlap_fraction(dist, delivery_radius_km) > max_ov:
                conflicts.append((i, j))
    t_solve = _time.perf_counter()
    print(
        f"[cloud_kitchen.optimizer] pool={n}/{len(eligible)} eligible, "
        f"conflicts={len(conflicts)}, prep={t_solve - t_prep:.3f}s"
    )

    if use_pulp:
        pulp_res = _solve_with_pulp(pool, conflicts, max_kitchens)
        if pulp_res is not None:
            return pulp_res

        scipy_res = _solve_with_scipy_milp(pool, conflicts, max_kitchens)
        if scipy_res is not None:
            return scipy_res

    # Deterministic greedy fallback respecting exact overlap constraints
    conflict_adj: Dict[int, set] = {i: set() for i in range(n)}
    for i, j in conflicts:
        conflict_adj[i].add(j)
        conflict_adj[j].add(i)

    selected_idx: List[int] = []
    blocked: set = set()
    for i in range(n):
        if len(selected_idx) >= max_kitchens:
            break
        if i in blocked:
            continue
        selected_idx.append(i)
        blocked.update(conflict_adj[i])

    chosen = [pool[i] for i in selected_idx]
    total_profit = sum(float(c["monthly_profit"]) for c in chosen)
    return [str(c["grid_id"]) for c in chosen], round(total_profit, 2), "Greedy Overlap Heuristic"
