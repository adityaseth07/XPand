"""
src/verticals/restaurant/features.py
====================================
Feature definitions, data provenance tags, and pure-Python SRTM elevation /
flood-risk readers for the Restaurant & Cafe vertical.

Note on backward compatibility:
  The currently persisted `models/lgbm_model.pkl` expects 15 features
  (13 from feature_engineering.py + gwr_intercept + gwr_local_r2).
  We keep those exact 15 marked `used_by_current_model=True` so live
  inference never breaks, while also registering the new real-data
  contextual features (`elevation_m`, `flood_risk_score`,
  `nighttime_light_intensity`) with `used_by_current_model=False` until
  retraining is performed.
"""

import math
import os
import struct
from typing import Dict, List, Optional, Tuple

from src.verticals.base import DataProvenance, FeatureSpec


# ──────────────────────────────────────────────────────────────────────
# Restaurant & Cafe feature catalog with explicit provenance
# ──────────────────────────────────────────────────────────────────────

RESTAURANT_FEATURE_SPECS: List[FeatureSpec] = [
    # --- Active 15 features expected by models/lgbm_model.pkl ---
    FeatureSpec(
        name="pop_density",
        provenance=DataProvenance.OBSERVED,
        source="WorldPop 100m raster",
        description="Residential population density (people per km²)",
        category="demographics",
        used_by_current_model=True,
    ),
    FeatureSpec(
        name="pop_density_log",
        provenance=DataProvenance.OBSERVED,
        source="Derived: ln(1 + pop_density)",
        description="Log-transformed population density for tree splits",
        category="demographics",
        used_by_current_model=True,
    ),
    FeatureSpec(
        name="competitor_count",
        provenance=DataProvenance.OBSERVED,
        source="OpenStreetMap Overpass API",
        description="Mapped restaurants/cafes inside this 500m cell",
        category="competition",
        used_by_current_model=True,
    ),
    FeatureSpec(
        name="competitor_density_1km",
        provenance=DataProvenance.OBSERVED,
        source="OpenStreetMap spatial query",
        description="Mapped restaurants/cafes within 1 km radius",
        category="competition",
        used_by_current_model=True,
    ),
    FeatureSpec(
        name="nearest_competitor_km",
        provenance=DataProvenance.OBSERVED,
        source="OpenStreetMap cKDTree",
        description="Distance in km to nearest mapped competitor",
        category="competition",
        used_by_current_model=True,
    ),
    FeatureSpec(
        name="market_saturation",
        provenance=DataProvenance.PUBLIC_PROXY,
        source="Derived from OSM competitor count / population",
        description="Proxy for local supply-to-demand saturation (0-1)",
        category="competition",
        used_by_current_model=True,
    ),
    FeatureSpec(
        name="opportunity_gap",
        provenance=DataProvenance.PUBLIC_PROXY,
        source="Derived from WorldPop + OSM competition",
        description="Proxy index for high population with lower mapped competition",
        category="demand",
        used_by_current_model=True,
    ),
    FeatureSpec(
        name="income_index",
        provenance=DataProvenance.SYNTHETIC,
        source="Synthetic placeholder (replace with VIIRS + Census)",
        description="Proxy for area affluence (0-1)",
        category="demographics",
        used_by_current_model=True,
    ),
    FeatureSpec(
        name="road_density",
        provenance=DataProvenance.SYNTHETIC,
        source="Synthetic placeholder (replace with OSMnx)",
        description="Local road network density",
        category="infrastructure",
        used_by_current_model=True,
    ),
    FeatureSpec(
        name="transit_stops",
        provenance=DataProvenance.SYNTHETIC,
        source="Synthetic placeholder (replace with OSM transit)",
        description="Public transit access count",
        category="infrastructure",
        used_by_current_model=True,
    ),
    FeatureSpec(
        name="warehouse_proximity_km",
        provenance=DataProvenance.SYNTHETIC,
        source="Synthetic placeholder",
        description="Distance to nearest supply hub / warehouse",
        category="operations",
        used_by_current_model=True,
    ),
    FeatureSpec(
        name="lag_profitable",
        provenance=DataProvenance.ESTIMATED,
        source="PySAL Queen contiguity spatial lag",
        description="Spatial lag of neighbouring cell profitability label",
        category="spatial",
        used_by_current_model=True,
    ),
    FeatureSpec(
        name="lag_pop_density",
        provenance=DataProvenance.OBSERVED,
        source="PySAL Queen contiguity spatial lag of WorldPop",
        description="Average population density of neighbouring cells",
        category="spatial",
        used_by_current_model=True,
    ),
    FeatureSpec(
        name="gwr_intercept",
        provenance=DataProvenance.ESTIMATED,
        source="Geographically Weighted Regression (mgwr)",
        description="Spatially varying baseline intercept",
        category="spatial",
        used_by_current_model=True,
    ),
    FeatureSpec(
        name="gwr_local_r2",
        provenance=DataProvenance.ESTIMATED,
        source="Geographically Weighted Regression (mgwr)",
        description="Local goodness-of-fit R² for spatial context",
        category="spatial",
        used_by_current_model=True,
    ),
    # --- Contextual real-data features (Phase 1 enrichment, not yet in pkl model) ---
    FeatureSpec(
        name="elevation_m",
        provenance=DataProvenance.OBSERVED,
        source="SRTM 30m DEM (AWS Open Data)",
        description="Ground elevation above sea level in metres",
        category="risk",
        used_by_current_model=False,
    ),
    FeatureSpec(
        name="flood_risk_score",
        provenance=DataProvenance.PUBLIC_PROXY,
        source="Derived from SRTM 30m relative city elevation",
        description="Relative low-lying terrain flood-exposure proxy (0 low - 1 high)",
        category="risk",
        used_by_current_model=False,
    ),
    FeatureSpec(
        name="nighttime_light_intensity",
        provenance=DataProvenance.PUBLIC_PROXY,
        source="VIIRS VNL 2024 annual composite",
        description="Satellite radiance proxy for urban economic activity",
        category="demographics",
        used_by_current_model=False,
    ),
]

CURRENT_MODEL_FEATURES: List[str] = [
    s.name for s in RESTAURANT_FEATURE_SPECS if s.used_by_current_model
]


def get_restaurant_provenance_overrides(
    city_key: str,
    is_real_data: bool,
    has_srtm: bool = False,
    has_viirs: bool = False,
) -> Dict[str, DataProvenance]:
    """
    Return per-city provenance overrides.

    For non-Delhi cities where WorldPop/OSM features are currently generated
    synthetically via center-periphery gravity decay, honestly downgrade
    those features to SYNTHETIC so the UI never overstates confidence.
    """
    overrides: Dict[str, DataProvenance] = {}
    if not is_real_data:
        for spec in RESTAURANT_FEATURE_SPECS:
            if spec.used_by_current_model and spec.provenance in (
                DataProvenance.OBSERVED,
                DataProvenance.PUBLIC_PROXY,
            ):
                overrides[spec.name] = DataProvenance.SYNTHETIC
            elif spec.name == "lag_pop_density":
                overrides[spec.name] = DataProvenance.SYNTHETIC

    if not has_srtm:
        overrides["elevation_m"] = DataProvenance.SYNTHETIC
        overrides["flood_risk_score"] = DataProvenance.SYNTHETIC

    if not has_viirs:
        overrides["nighttime_light_intensity"] = DataProvenance.SYNTHETIC

    return overrides


# ──────────────────────────────────────────────────────────────────────
# Pure-Python SRTM .hgt reader (no rasterio/GDAL required)
# ──────────────────────────────────────────────────────────────────────

_SRTM_VOID = -32768
_SRTM1_SIZE = 3601  # 1 arc-second (~30m): 3601 x 3601 big-endian int16
_SRTM3_SIZE = 1201  # 3 arc-second (~90m): 1201 x 1201 big-endian int16


def _tile_name_for_coord(lat: float, lon: float) -> Tuple[str, int, int]:
    """Return (tile_name, base_lat, base_lon) for a WGS84 coordinate."""
    base_lat = math.floor(lat)
    base_lon = math.floor(lon)
    lat_prefix = "N" if base_lat >= 0 else "S"
    lon_prefix = "E" if base_lon >= 0 else "W"
    name = f"{lat_prefix}{abs(base_lat):02d}{lon_prefix}{abs(base_lon):03d}"
    return name, base_lat, base_lon


def sample_srtm_elevation(
    lat: float,
    lon: float,
    srtm_dir: str,
) -> Optional[float]:
    """
    Sample exact ground elevation (metres) from local SRTM `.hgt` tiles.

    Uses direct file seek (2 bytes) instead of loading the 25 MB tile into
    memory, so lookups take microseconds with zero external dependencies.

    Returns None if the tile is missing or the sample is a void (-32768).
    """
    tile_name, base_lat, base_lon = _tile_name_for_coord(lat, lon)
    hgt_path = os.path.join(srtm_dir, f"{tile_name}.hgt")
    if not os.path.isfile(hgt_path):
        return None

    file_size = os.path.getsize(hgt_path)
    if file_size == _SRTM1_SIZE * _SRTM1_SIZE * 2:
        n = _SRTM1_SIZE
    elif file_size == _SRTM3_SIZE * _SRTM3_SIZE * 2:
        n = _SRTM3_SIZE
    else:
        return None

    # SRTM tiles store rows north-to-south: row 0 = base_lat + 1, row n-1 = base_lat
    frac_lat = lat - base_lat
    frac_lon = lon - base_lon
    row = int(round((1.0 - frac_lat) * (n - 1)))
    col = int(round(frac_lon * (n - 1)))
    row = max(0, min(n - 1, row))
    col = max(0, min(n - 1, col))

    offset = (row * n + col) * 2
    try:
        with open(hgt_path, "rb") as f:
            f.seek(offset)
            raw = f.read(2)
        if len(raw) != 2:
            return None
        val = struct.unpack(">h", raw)[0]
        if val == _SRTM_VOID:
            return None
        return float(val)
    except OSError:
        return None


def compute_flood_risk_from_elevation(
    elevation_m: Optional[float],
    city_elev_min: float,
    city_elev_max: float,
) -> Optional[float]:
    """
    Compute a normalized relative flood-exposure proxy (0.0 - 1.0) within a city.

    IMPORTANT: This is a terrain-elevation proxy only (lower relative terrain
    scores higher). It does NOT replace municipal stormwater/hydrological flood
    hazard maps.
    """
    if elevation_m is None:
        return None
    span = max(city_elev_max - city_elev_min, 1.0)
    relative = (elevation_m - city_elev_min) / span
    risk = 1.0 - max(0.0, min(1.0, relative))
    return round(risk, 4)
