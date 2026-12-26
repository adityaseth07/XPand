"""
scripts/extract_geo_features.py
===============================
Validates and extracts real geospatial features from downloaded raw data:
  1. SRTM 30m elevation tiles (.hgt) — pure Python, zero GIS dependencies!
     Reads real ground elevation for Delhi, Mumbai, and Bangalore and saves
     city-level elevation / flood-risk proxy stats to data/processed/geo_enrichment/.
  2. VIIRS VNL 2024 nighttime lights (.tif) — locates the nested GeoTIFF
     inside data/raw/viirs/ and clips it to India / target city bounding boxes
     (requires `rasterio` to read GeoTIFF rasters).

Usage:
    python scripts/extract_geo_features.py
"""

import json
import os
import sys
from typing import Dict, List, Optional

# Ensure project root is importable
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from src.verticals.restaurant.features import (
    sample_srtm_elevation,
    compute_flood_risk_from_elevation,
)

RAW_DIR = os.path.join(BASE_DIR, "data", "raw")
SRTM_DIR = os.path.join(RAW_DIR, "srtm")
VIIRS_DIR = os.path.join(RAW_DIR, "viirs")
OUT_DIR = os.path.join(BASE_DIR, "data", "processed", "geo_enrichment")

# Target cities matching SRTM tiles downloaded in data/raw/srtm/
CITY_BBOXES: Dict[str, Dict] = {
    "delhi": {
        "name": "Delhi NCR",
        "bbox": (76.85, 28.40, 77.35, 28.85),  # min_lon, min_lat, max_lon, max_lat
    },
    "mumbai": {
        "name": "Mumbai",
        "bbox": (72.75, 18.88, 73.05, 19.28),
    },
    "bangalore": {
        "name": "Bangalore",
        "bbox": (77.45, 12.85, 77.75, 13.15),
    },
}

INDIA_BBOX = (68.0, 6.5, 97.5, 37.5)  # min_lon, min_lat, max_lon, max_lat


def find_viirs_tif() -> Optional[str]:
    """Recursively locate the largest .tif file inside data/raw/viirs/."""
    if not os.path.isdir(VIIRS_DIR):
        return None
    candidates: List[str] = []
    for root, _, files in os.walk(VIIRS_DIR):
        for fname in files:
            if fname.lower().endswith(".tif") and not fname.lower().endswith(".tmp"):
                fpath = os.path.join(root, fname)
                if os.path.isfile(fpath) and os.path.getsize(fpath) > 1024 * 1024:
                    candidates.append(fpath)
    if not candidates:
        return None
    # Prefer already-clipped India file if present, otherwise largest global file
    for c in candidates:
        if "india" in os.path.basename(c).lower():
            return c
    return max(candidates, key=os.path.getsize)


def extract_srtm_city_stats(sample_grid_n: int = 25) -> Dict[str, Dict]:
    """
    Sample a uniform grid over each target city from local SRTM .hgt tiles
    to compute verified min/max/median elevation statistics.
    """
    stats: Dict[str, Dict] = {}
    if not os.path.isdir(SRTM_DIR):
        print("[SRTM] Directory not found:", SRTM_DIR)
        return stats

    hgt_files = sorted(f for f in os.listdir(SRTM_DIR) if f.lower().endswith(".hgt"))
    print(f"[SRTM] Found {len(hgt_files)} .hgt tile(s) in {SRTM_DIR}")

    for city_key, cfg in CITY_BBOXES.items():
        min_lon, min_lat, max_lon, max_lat = cfg["bbox"]
        samples: List[float] = []
        for i in range(sample_grid_n):
            lat = min_lat + (max_lat - min_lat) * (i / max(sample_grid_n - 1, 1))
            for j in range(sample_grid_n):
                lon = min_lon + (max_lon - min_lon) * (j / max(sample_grid_n - 1, 1))
                elev = sample_srtm_elevation(lat, lon, SRTM_DIR)
                if elev is not None:
                    samples.append(elev)

        if not samples:
            print(f"  [SKIP] {cfg['name']}: no SRTM coverage")
            continue

        samples_sorted = sorted(samples)
        n = len(samples_sorted)
        p5 = samples_sorted[max(0, int(0.05 * (n - 1)))]
        p50 = samples_sorted[n // 2]
        p95 = samples_sorted[min(n - 1, int(0.95 * (n - 1)))]

        stats[city_key] = {
            "city": cfg["name"],
            "sample_count": n,
            "elev_min_m": round(samples_sorted[0], 1),
            "elev_p05_m": round(p5, 1),
            "elev_median_m": round(p50, 1),
            "elev_p95_m": round(p95, 1),
            "elev_max_m": round(samples_sorted[-1], 1),
        }
        sample_risk = compute_flood_risk_from_elevation(p50, p5, p95)
        print(
            f"  [OK] {cfg['name']}: {n} samples | "
            f"min={samples_sorted[0]:.1f}m, median={p50:.1f}m, max={samples_sorted[-1]:.1f}m "
            f"(median rel. flood proxy={sample_risk})"
        )

    return stats


def clip_viirs_if_possible(viirs_path: str) -> Dict[str, object]:
    """
    Clip the global VIIRS 2024 GeoTIFF to India and extract city stats
    if `rasterio` is installed. Otherwise report clear instructions.
    """
    size_mb = os.path.getsize(viirs_path) / (1024 * 1024)
    print(f"[VIIRS] Located GeoTIFF: {viirs_path} ({size_mb:.1f} MB)")

    if "india" in os.path.basename(viirs_path).lower():
        print("  [OK] Already clipped to India.")
        return {"status": "clipped", "path": viirs_path, "size_mb": round(size_mb, 1)}

    try:
        import numpy as np
        import rasterio
        from rasterio.windows import from_bounds
    except ImportError:
        print(
            "  [INFO] `rasterio` is not installed in this Python environment.\n"
            "         Once you activate your ML env (`pip install rasterio`), re-run\n"
            "         this script to clip the 11 GB global file down to India (~20-50 MB)."
        )
        return {
            "status": "present_needs_clip",
            "path": viirs_path,
            "size_mb": round(size_mb, 1),
            "reason": "rasterio_not_installed",
        }

    india_out = os.path.join(VIIRS_DIR, "viirs_india_2024.tif")
    min_lon, min_lat, max_lon, max_lat = INDIA_BBOX
    print(f"  [CLIPPING] Extracting India bbox {INDIA_BBOX} -> {india_out}")

    with rasterio.open(viirs_path) as src:
        window = from_bounds(min_lon, min_lat, max_lon, max_lat, src.transform)
        data = src.read(1, window=window)
        transform = src.window_transform(window)
        profile = src.profile.copy()
        profile.update({
            "height": data.shape[0],
            "width": data.shape[1],
            "transform": transform,
            "compress": "deflate",
        })
        with rasterio.open(india_out, "w", **profile) as dst:
            dst.write(data, 1)

        city_stats = {}
        for city_key, cfg in CITY_BBOXES.items():
            c_win = from_bounds(*cfg["bbox"], src.transform)
            c_arr = src.read(1, window=c_win)
            valid = c_arr[np.isfinite(c_arr) & (c_arr >= 0)]
            if valid.size > 0:
                city_stats[city_key] = {
                    "mean_radiance": round(float(np.mean(valid)), 3),
                    "median_radiance": round(float(np.median(valid)), 3),
                    "p90_radiance": round(float(np.percentile(valid, 90)), 3),
                    "max_radiance": round(float(np.max(valid)), 3),
                }

    out_mb = os.path.getsize(india_out) / (1024 * 1024)
    print(f"  [OK] Clipped India raster saved: {india_out} ({out_mb:.1f} MB)")
    return {
        "status": "clipped",
        "path": india_out,
        "size_mb": round(out_mb, 1),
        "city_stats": city_stats,
    }


def main() -> int:
    os.makedirs(OUT_DIR, exist_ok=True)
    print("=" * 60)
    print("X-Pand Geo Enrichment Extraction (SRTM + VIIRS)")
    print("=" * 60)

    srtm_stats = extract_srtm_city_stats()

    viirs_path = find_viirs_tif()
    if viirs_path:
        viirs_info = clip_viirs_if_possible(viirs_path)
    else:
        print("[VIIRS] No GeoTIFF found in", VIIRS_DIR)
        viirs_info = {"status": "missing"}

    summary = {
        "srtm_city_stats": srtm_stats,
        "viirs": viirs_info,
    }
    summary_path = os.path.join(OUT_DIR, "geo_enrichment_summary.json")
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print(f"\n[OK] Summary saved -> {summary_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
