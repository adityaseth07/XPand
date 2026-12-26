"""
src/city_grids.py
==================
Multi-city grid generation for the X-Pand.AI Geospatial Profitability
Predictor.

Defines bounding boxes for multiple Indian cities and generates grids
with synthetic features on-the-fly so that the LightGBM model can
score any city dynamically.

Delhi uses real WorldPop + OSM data (already processed).
Other cities get plausible synthetic features with city-specific
population & competition estimates.
"""

import math
import numpy as np
import geopandas as gpd
from shapely.geometry import Polygon


# ──────────────────────────────────────────────────────────────────────
# City definitions — (min_lon, min_lat, max_lon, max_lat)
# Plus metadata for realistic synthetic feature generation
# ──────────────────────────────────────────────────────────────────────

CITY_CONFIGS = {
    "delhi": {
        "name": "Delhi NCR",
        "bbox": (76.85, 28.40, 77.35, 28.85),
        "map_center": {"lat": 28.65, "lon": 77.10},
        "zoom": 10.2,
        "pop_mean": 12000,
        "pop_std": 5000,
        "competitor_lambda": 4,
        "income_range": (0.4, 1.0),
        "is_real_data": True,
    },
    "mumbai": {
        "name": "Mumbai",
        "bbox": (72.75, 18.88, 73.05, 19.28),
        "map_center": {"lat": 19.08, "lon": 72.88},
        "zoom": 11,
        "pop_mean": 21000,
        "pop_std": 8000,
        "competitor_lambda": 6,
        "income_range": (0.4, 1.0),
        "is_real_data": False,
        "mask_water_with_srtm": True,
    },
    "bangalore": {
        "name": "Bangalore",
        "bbox": (77.45, 12.85, 77.75, 13.15),
        "map_center": {"lat": 13.00, "lon": 77.60},
        "zoom": 11,
        "pop_mean": 13000,
        "pop_std": 5000,
        "competitor_lambda": 5,
        "income_range": (0.35, 1.0),
        "is_real_data": False,
    },
    "hyderabad": {
        "name": "Hyderabad",
        "bbox": (78.30, 17.30, 78.60, 17.55),
        "map_center": {"lat": 17.43, "lon": 78.45},
        "zoom": 11,
        "pop_mean": 11000,
        "pop_std": 4500,
        "competitor_lambda": 4,
        "income_range": (0.3, 0.9),
        "is_real_data": False,
    },
    "chennai": {
        "name": "Chennai",
        "bbox": (80.15, 12.95, 80.35, 13.20),
        "map_center": {"lat": 13.08, "lon": 80.25},
        "zoom": 11,
        "pop_mean": 14000,
        "pop_std": 5500,
        "competitor_lambda": 5,
        "income_range": (0.35, 0.95),
        "is_real_data": False,
    },
    "pune": {
        "name": "Pune",
        "bbox": (73.72, 18.42, 74.00, 18.62),
        "map_center": {"lat": 18.52, "lon": 73.86},
        "zoom": 11,
        "pop_mean": 9000,
        "pop_std": 4000,
        "competitor_lambda": 3,
        "income_range": (0.3, 0.9),
        "is_real_data": False,
    },
    "kolkata": {
        "name": "Kolkata",
        "bbox": (88.25, 22.45, 88.50, 22.70),
        "map_center": {"lat": 22.57, "lon": 88.37},
        "zoom": 11.5,
        "pop_mean": 15000,
        "pop_std": 6000,
        "competitor_lambda": 5,
        "income_range": (0.3, 0.85),
        "is_real_data": False,
    },
    "ahmedabad": {
        "name": "Ahmedabad",
        "bbox": (72.48, 22.95, 72.72, 23.15),
        "map_center": {"lat": 23.05, "lon": 72.60},
        "zoom": 11,
        "pop_mean": 8500,
        "pop_std": 3500,
        "competitor_lambda": 3,
        "income_range": (0.35, 0.85),
        "is_real_data": False,
    },
    "jaipur": {
        "name": "Jaipur",
        "bbox": (75.70, 26.80, 75.95, 27.00),
        "map_center": {"lat": 26.90, "lon": 75.83},
        "zoom": 11.5,
        "pop_mean": 8000,
        "pop_std": 3500,
        "competitor_lambda": 3,
        "income_range": (0.35, 0.85),
        "is_real_data": False,
    },
    "lucknow": {
        "name": "Lucknow",
        "bbox": (80.85, 26.78, 81.10, 26.98),
        "map_center": {"lat": 26.88, "lon": 80.97},
        "zoom": 11,
        "pop_mean": 7500,
        "pop_std": 3000,
        "competitor_lambda": 3,
        "income_range": (0.3, 0.85),
        "is_real_data": False,
    },
    "chandigarh": {
        "name": "Chandigarh",
        "bbox": (76.68, 30.68, 76.84, 30.80),
        "map_center": {"lat": 30.74, "lon": 76.76},
        "zoom": 12,
        "pop_mean": 6000,
        "pop_std": 2000,
        "competitor_lambda": 2,
        "income_range": (0.4, 0.95),
        "is_real_data": False,
    },
    "kochi": {
        "name": "Kochi",
        "bbox": (76.20, 9.90, 76.40, 10.10),
        "map_center": {"lat": 10.00, "lon": 76.30},
        "zoom": 12,
        "pop_mean": 6500,
        "pop_std": 2500,
        "competitor_lambda": 2,
        "income_range": (0.3, 0.85),
        "is_real_data": False,
    },
    "indore": {
        "name": "Indore",
        "bbox": (75.78, 22.65, 75.98, 22.80),
        "map_center": {"lat": 22.73, "lon": 75.88},
        "zoom": 12,
        "pop_mean": 7000,
        "pop_std": 3000,
        "competitor_lambda": 2,
        "income_range": (0.35, 0.85),
        "is_real_data": False,
    },
    "bhopal": {
        "name": "Bhopal",
        "bbox": (77.32, 23.18, 77.52, 23.33),
        "map_center": {"lat": 23.26, "lon": 77.42},
        "zoom": 12,
        "pop_mean": 6800,
        "pop_std": 2800,
        "competitor_lambda": 2,
        "income_range": (0.3, 0.80),
        "is_real_data": False,
    },
    "coimbatore": {
        "name": "Coimbatore",
        "bbox": (76.90, 10.95, 77.10, 11.10),
        "map_center": {"lat": 11.03, "lon": 77.00},
        "zoom": 12,
        "pop_mean": 6500,
        "pop_std": 2500,
        "competitor_lambda": 2,
        "income_range": (0.35, 0.85),
        "is_real_data": False,
    },
    "jalandhar": {
        "name": "Jalandhar",
        "bbox": (75.50, 31.28, 75.65, 31.40),
        "map_center": {"lat": 31.34, "lon": 75.575},
        "zoom": 12.0,
        "pop_mean": 6500,
        "pop_std": 2500,
        "competitor_lambda": 2,
        "income_range": (0.3, 0.80),
        "is_real_data": False,
    },
}


def get_city_coverage_info(city_key, srtm_dir=None, viirs_dir=None):
    """
    Distinguish the three coverage tiers recommended by review:
      1. Geographic coverage : city bbox can be gridded & mapped (all 16 cities)
      2. Feature coverage    : real vs proxy vs synthetic inputs present on disk
      3. Model validation    : False until evaluated on real outlet outcomes

    Returns a dict suitable for GET /cities and provenance reporting.
    """
    import os

    cfg = get_city_config(city_key)
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    srtm_root = srtm_dir or os.path.join(base_dir, "data", "raw", "srtm")
    viirs_root = viirs_dir or os.path.join(base_dir, "data", "raw", "viirs")

    is_real_data = bool(cfg.get("is_real_data", False))

    # Detect SRTM coverage for city center tile
    has_srtm = False
    center = cfg["map_center"]
    lat_i = math.floor(center["lat"])
    lon_i = math.floor(center["lon"])
    tile_name = f"{'N' if lat_i >= 0 else 'S'}{abs(lat_i):02d}{'E' if lon_i >= 0 else 'W'}{abs(lon_i):03d}.hgt"
    if os.path.isfile(os.path.join(srtm_root, tile_name)):
        has_srtm = True

    # Detect VIIRS GeoTIFF (clipped or global, searching subfolders)
    has_viirs = False
    if os.path.isdir(viirs_root):
        for root, _, files in os.walk(viirs_root):
            for fname in files:
                if fname.lower().endswith(".tif"):
                    fpath = os.path.join(root, fname)
                    if os.path.isfile(fpath) and os.path.getsize(fpath) > 1024 * 1024:
                        has_viirs = True
                        break
            if has_viirs:
                break

    if is_real_data and has_srtm:
        coverage_status = "full"
        notes = "WorldPop + OSM mapped features + SRTM elevation (synthetic labels)"
    elif is_real_data:
        coverage_status = "partial"
        notes = "WorldPop + OSM mapped features (synthetic labels)"
    elif has_srtm:
        coverage_status = "partial"
        mask_parts = []
        if cfg.get("mask_water_with_srtm"):
            mask_parts.append("SRTM (>0m) water mask")
        if has_viirs:
            mask_parts.append("VIIRS 2024 urban-footprint mask")
        mask_note = f" Boundary clipped via {' + '.join(mask_parts)}." if mask_parts else ""
        notes = f"SRTM elevation ready; population & OSM features currently synthetic.{mask_note} Municipal ward boundary shapefile not yet loaded."
    else:
        coverage_status = "synthetic"
        mask_note = " Boundary clipped via VIIRS 2024 urban-footprint mask." if has_viirs else ""
        notes = f"Features currently generated synthetically for demo.{mask_note} Municipal ward boundary shapefile not yet loaded."

    return {
        "is_real_data": is_real_data,
        "has_srtm": has_srtm,
        "has_viirs": has_viirs,
        "is_model_validated": False,  # Honest flag: no real outlet outcome labels yet
        "coverage_status": coverage_status,
        "data_notes": notes,
        "supported_verticals": ["restaurant", "cloud_kitchen", "warehouse"],
    }


def get_city_list():
    """Return a list of (city_key, display_name) tuples."""
    return [(k, v["name"]) for k, v in CITY_CONFIGS.items()]


def get_city_config(city_key):
    """Return config dict for a city, or raise KeyError."""
    if city_key not in CITY_CONFIGS:
        raise KeyError(
            f"Unknown city '{city_key}'. "
            f"Available: {list(CITY_CONFIGS.keys())}"
        )
    return CITY_CONFIGS[city_key]


def build_city_grid(city_key, cell_size_meters=500):
    """
    Build a GeoDataFrame grid for the given city.

    Returns
    -------
    gdf : geopandas.GeoDataFrame
        Grid with columns: grid_id, centroid_lat, centroid_lon, geometry,
        coordinates (for PyDeck PolygonLayer).
    """
    cfg = get_city_config(city_key)
    bbox = cfg["bbox"]
    min_lon, min_lat, max_lon, max_lat = bbox

    mean_lat = (min_lat + max_lat) / 2.0
    meters_per_deg_lat = 111_000.0
    meters_per_deg_lon = 111_000.0 * math.cos(math.radians(mean_lat))

    cell_height_deg = cell_size_meters / meters_per_deg_lat
    cell_width_deg = cell_size_meters / meters_per_deg_lon

    n_cols = int(math.ceil((max_lon - min_lon) / cell_width_deg))
    n_rows = int(math.ceil((max_lat - min_lat) / cell_height_deg))

    grid_ids = []
    geometries = []
    centroid_lats = []
    centroid_lons = []
    idx = 0

    import os
    from collections import deque

    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    srtm_dir = os.path.join(base_dir, "data", "raw", "srtm")
    use_srtm_mask = bool(cfg.get("mask_water_with_srtm", False)) and os.path.isdir(srtm_dir)
    sample_srtm_fn = None
    if use_srtm_mask:
        try:
            from src.verticals.restaurant.features import sample_srtm_elevation
            sample_srtm_fn = sample_srtm_elevation
        except Exception:
            sample_srtm_fn = None

    # Optional real VIIRS 2024 urban-footprint mask (removes dark rural/water margins)
    viirs_path = os.path.join(base_dir, "data", "raw", "viirs", "viirs_india_2024.tif")
    viirs_arr = None
    viirs_transform = None
    viirs_thresh = None
    if os.path.isfile(viirs_path):
        try:
            import rasterio
            from rasterio.windows import from_bounds
            with rasterio.open(viirs_path) as src:
                win = from_bounds(min_lon, min_lat, max_lon, max_lat, src.transform)
                raw = src.read(1, window=win)
                viirs_transform = src.window_transform(win)
            clean = np.where(np.isfinite(raw) & (raw >= 0), raw, 0.0)
            if clean.size > 0 and clean.max() > 2.0:
                viirs_arr = clean
                # Adaptive urban threshold: remove dark rural/ocean margins without gutting smaller cities
                med = float(np.median(clean))
                viirs_thresh = max(4.0, min(12.0, med * 0.25))
        except Exception:
            viirs_arr = None

    kept_mask = np.ones((n_rows, n_cols), dtype=bool)
    masked_water = 0
    masked_viirs = 0

    for row in range(n_rows):
        for col in range(n_cols):
            x_min = min_lon + col * cell_width_deg
            x_max = min_lon + (col + 1) * cell_width_deg
            y_min = min_lat + row * cell_height_deg
            y_max = min_lat + (row + 1) * cell_height_deg
            c_lat = (y_min + y_max) / 2.0
            c_lon = (x_min + x_max) / 2.0

            # 1) SRTM (>0m) water mask for coastal cities
            if sample_srtm_fn is not None:
                c_elev = sample_srtm_fn(c_lat, c_lon, srtm_dir)
                if c_elev is not None and c_elev <= 0.0:
                    dx = (x_max - x_min) * 0.25
                    dy = (y_max - y_min) * 0.25
                    land_hits = 0
                    for plat, plon in (
                        (c_lat + dy, c_lon + dx),
                        (c_lat + dy, c_lon - dx),
                        (c_lat - dy, c_lon + dx),
                        (c_lat - dy, c_lon - dx),
                    ):
                        pe = sample_srtm_fn(plat, plon, srtm_dir)
                        if pe is not None and pe > 0.0:
                            land_hits += 1
                    if land_hits < 2:
                        kept_mask[row, col] = False
                        masked_water += 1
                        continue

            # 2) VIIRS 2024 urban-footprint mask (skips dark rural/forest/water cells)
            if viirs_arr is not None and viirs_transform is not None and viirs_thresh is not None:
                inv = ~viirs_transform
                px, py = inv * (c_lon, c_lat)
                ri, ci = int(py), int(px)
                if 0 <= ri < viirs_arr.shape[0] and 0 <= ci < viirs_arr.shape[1]:
                    if float(viirs_arr[ri, ci]) < viirs_thresh:
                        kept_mask[row, col] = False
                        masked_viirs += 1
                        continue

    # 3) Prune stray disconnected tiny islands (< 10 cells, e.g. harbour specks)
    pruned_stray = 0
    if kept_mask.sum() > 50 and (~kept_mask).any():
        visited = np.zeros((n_rows, n_cols), dtype=bool)
        for r0 in range(n_rows):
            for c0 in range(n_cols):
                if not kept_mask[r0, c0] or visited[r0, c0]:
                    continue
                comp = []
                q = deque([(r0, c0)])
                visited[r0, c0] = True
                while q:
                    rr, cc = q.popleft()
                    comp.append((rr, cc))
                    for dr in (-1, 0, 1):
                        for dc in (-1, 0, 1):
                            if dr == 0 and dc == 0:
                                continue
                            nr, nc = rr + dr, cc + dc
                            if 0 <= nr < n_rows and 0 <= nc < n_cols and kept_mask[nr, nc] and not visited[nr, nc]:
                                visited[nr, nc] = True
                                q.append((nr, nc))
                if len(comp) < 10:
                    for rr, cc in comp:
                        kept_mask[rr, cc] = False
                        pruned_stray += 1

    # Safety: never return an empty grid if a threshold was overly aggressive
    if not kept_mask.any():
        kept_mask[:, :] = True
        masked_water = masked_viirs = pruned_stray = 0

    for row in range(n_rows):
        for col in range(n_cols):
            if not kept_mask[row, col]:
                continue
            x_min = min_lon + col * cell_width_deg
            x_max = min_lon + (col + 1) * cell_width_deg
            y_min = min_lat + row * cell_height_deg
            y_max = min_lat + (row + 1) * cell_height_deg

            polygon = Polygon([
                (x_min, y_min), (x_max, y_min),
                (x_max, y_max), (x_min, y_max),
                (x_min, y_min),
            ])

            centroid = polygon.centroid
            grid_ids.append(f"{city_key}_{idx:05d}")
            geometries.append(polygon)
            centroid_lats.append(centroid.y)
            centroid_lons.append(centroid.x)
            idx += 1

    gdf = gpd.GeoDataFrame(
        {
            "grid_id": grid_ids,
            "centroid_lat": centroid_lats,
            "centroid_lon": centroid_lons,
        },
        geometry=geometries,
        crs="EPSG:4326",
    )

    # Pre-compute polygon coordinates for PyDeck PolygonLayer
    gdf["coordinates"] = gdf.geometry.apply(
        lambda geom: [list(c) for c in geom.exterior.coords]
    )

    parts = []
    if masked_water:
        parts.append(f"{masked_water} water via SRTM")
    if masked_viirs:
        parts.append(f"{masked_viirs} non-urban via VIIRS")
    if pruned_stray:
        parts.append(f"{pruned_stray} stray island cells")
    mask_msg = f", masked {', '.join(parts)}" if parts else ""
    print(
        f"[city_grids] Built grid for {cfg['name']}: "
        f"{len(gdf)} cells ({n_rows} rows x {n_cols} cols{mask_msg})"
    )
    return gdf


def generate_city_features(gdf, city_key, feature_names):
    """
    Generate synthetic feature values for a non-Delhi city grid so that
    the existing LightGBM model can score it.

    The feature columns are generated to match the training feature order
    exactly.

    Parameters
    ----------
    gdf : geopandas.GeoDataFrame
        Must have grid_id, centroid_lat, centroid_lon columns.
    city_key : str
        City identifier (e.g. 'jaipur').
    feature_names : list of str
        Ordered feature names the LightGBM model expects.

    Returns
    -------
    pandas.DataFrame
        DataFrame with columns = ['grid_id'] + feature_names.
    """
    import pandas as pd

    cfg = get_city_config(city_key)
    n = len(gdf)
    # Use a city-specific seed for reproducibility but variety
    seed = hash(city_key) % (2**31)
    rng = np.random.RandomState(seed)

    features = {"grid_id": gdf["grid_id"].values}

    # Latitude/longitude-based spatial variation for realism
    lats = gdf["centroid_lat"].values
    lons = gdf["centroid_lon"].values
    lat_norm = (lats - lats.min()) / max(lats.max() - lats.min(), 1e-9)
    lon_norm = (lons - lons.min()) / max(lons.max() - lons.min(), 1e-9)

    # Distance from city center creates urban-core-to-periphery gradient
    center_lat = cfg["map_center"]["lat"]
    center_lon = cfg["map_center"]["lon"]
    dist_from_center = np.sqrt(
        (lats - center_lat) ** 2 + (lons - center_lon) ** 2
    )
    # Normalise: 0 = center, 1 = edge
    dist_norm = dist_from_center / max(dist_from_center.max(), 1e-9)

    # Core urban areas (closer to center) have higher density
    urban_factor = 1.0 - dist_norm  # 1 at center, 0 at edge

    for feat in feature_names:
        if feat == "pop_density":
            base = cfg["pop_mean"] * (0.3 + 0.7 * urban_factor)
            noise = rng.normal(0, cfg["pop_std"] * 0.3, n)
            features[feat] = np.clip(base + noise, 100, None)

        elif feat == "pop_density_log":
            if "pop_density" in features:
                features[feat] = np.log1p(features["pop_density"])
            else:
                features[feat] = rng.uniform(5, 10, n)

        elif feat == "competitor_count":
            lam = cfg["competitor_lambda"] * (0.2 + 0.8 * urban_factor)
            features[feat] = rng.poisson(lam).astype(float)

        elif feat == "competitor_density_1km":
            lam = cfg["competitor_lambda"] * 2 * (0.3 + 0.7 * urban_factor)
            features[feat] = rng.poisson(lam).astype(float)

        elif feat == "nearest_competitor_km":
            # Denser areas → closer competitors
            base = 0.1 + 2.5 * dist_norm
            noise = rng.uniform(-0.05, 0.3, n)
            features[feat] = np.clip(base + noise, 0.01, 5.0)

        elif feat == "market_saturation":
            # Derived from competitor density
            if "competitor_density_1km" in features:
                cd = features["competitor_density_1km"]
                features[feat] = np.clip(cd / (np.percentile(cd, 95) + 1e-9), 0, 1)
            else:
                features[feat] = rng.uniform(0, 1, n)

        elif feat == "opportunity_gap":
            if "pop_density" in features and "market_saturation" in features:
                pop_norm = features["pop_density"] / max(
                    np.percentile(features["pop_density"], 95), 1
                )
                features[feat] = np.clip(
                    pop_norm - features["market_saturation"], 0, 1
                )
            else:
                features[feat] = rng.uniform(0, 1, n)

        elif feat == "income_index":
            lo, hi = cfg["income_range"]
            # Higher near center
            base = lo + (hi - lo) * (0.3 + 0.7 * urban_factor)
            noise = rng.uniform(-0.05, 0.05, n)
            features[feat] = np.clip(base + noise, lo, hi)

        elif feat == "road_density":
            base = 0.3 + 0.6 * urban_factor
            noise = rng.uniform(-0.1, 0.1, n)
            features[feat] = np.clip(base + noise, 0.1, 1.0)

        elif feat == "transit_stops":
            lam = 1 + 4 * urban_factor
            features[feat] = rng.poisson(lam).astype(float)

        elif feat == "warehouse_proximity_km":
            # Closer to center = shorter warehouse distance
            base = 1.0 + 12.0 * dist_norm
            noise = rng.uniform(-0.5, 1.0, n)
            features[feat] = np.clip(base + noise, 0.3, 20.0)

        elif feat == "lag_profitable":
            # Spatial lag — synthetic approximation using neighbor averaging
            features[feat] = 0.1 * urban_factor + rng.uniform(0, 0.05, n)

        elif feat == "lag_pop_density":
            if "pop_density" in features:
                # Smooth version of pop_density
                features[feat] = features["pop_density"] * (
                    0.8 + 0.2 * rng.uniform(0, 1, n)
                )
            else:
                features[feat] = rng.uniform(2000, 15000, n)

        elif feat in ("gwr_intercept",):
            features[feat] = rng.uniform(-0.1, 0.3, n)

        elif feat in ("gwr_local_r2",):
            features[feat] = rng.uniform(0.3, 0.9, n)

        else:
            # Unknown feature — fill with zeros
            print(f"[city_grids] WARNING: Unknown feature '{feat}' — filling with 0")
            features[feat] = np.zeros(n)

    df = pd.DataFrame(features)
    print(
        f"[city_grids] Generated {len(feature_names)} features for "
        f"{cfg['name']} ({n} cells)"
    )
    return df
