# X-Pand Data Gathering Checklist

> Download everything into `c:\Users\adity\Documents\XPand\data\raw\` — create subfolders as listed below.
> Total estimated download: ~4-6 GB

---

## Folder Structure to Create

```
XPand/
└── data/
    └── raw/
        ├── worldpop/          # Population rasters (.tif)
        ├── census/            # Census 2011 tables (.csv/.xlsx)
        ├── osm/               # OpenStreetMap extracts (.osm.pbf)
        ├── viirs/             # Nighttime lights raster (.tif)
        ├── srtm/              # Elevation raster (.tif/.hgt)
        ├── trai/              # Telecom subscriber data (.csv/.xlsx)
        ├── nhai/              # Highway shapefiles (.shp)
        ├── railways/          # Station locations (.csv)
        └── osrm/              # Routing engine data (auto-generated)
```

---

## 🔴 MUST HAVE — Core Data (Without These, Nothing Works)

### 1. WorldPop Population Density Raster

| Detail | Value |
|--------|-------|
| **What** | 100m resolution population density for India |
| **Used by** | All 3 verticals — `pop_density`, `pop_density_log` |
| **Format** | GeoTIFF (.tif) |
| **Size** | ~500 MB |
| **Download URL** | https://hub.worldpop.org/geodata/summary?id=49703 |
| **Exact file** | `ind_ppp_2020_constrained.tif` (or latest year available) |
| **Save to** | `data/raw/worldpop/ind_ppp_2020_constrained.tif` |

**Steps**:
1. Go to the URL above
2. Look for "India" → "Population Density" → "Constrained individual countries 2020"
3. Download the GeoTIFF
4. If direct link doesn't work, try: https://data.worldpop.org/GIS/Population_Density/Global_2000_2020_Constrained/2020/IND/ind_ppp_2020_constrained.tif

> [!NOTE]
> We already have WorldPop integration in the current codebase. This is just making sure you have the actual raster file locally.

---

### 2. OpenStreetMap Data (POIs, Roads, Land Use, Transit)

| Detail | Value |
|--------|-------|
| **What** | Complete OSM extract for India — restaurants, roads, transit, land use, buildings |
| **Used by** | All 3 verticals — `restaurant_count`, `road_density`, `transit_accessibility`, `poi_diversity`, `commercial_landuse_pct`, `industrial_landuse_pct`, etc. |
| **Format** | PBF (.osm.pbf) |
| **Size** | ~1.5 GB for all India |
| **Download URL** | https://download.geofabrik.de/asia/india-latest.osm.pbf |
| **Save to** | `data/raw/osm/india-latest.osm.pbf` |

**Steps**:
1. Go to https://download.geofabrik.de/asia/india.html
2. Click "india-latest.osm.pbf" to download
3. This contains ALL POIs, roads, buildings, land use — our code will extract what we need via `osmnx`

> [!TIP]
> If 1.5 GB is too big, you can download **city-level extracts** instead. But the full India file is easier to work with.

**Alternative — download per city** (smaller files):
- Delhi: https://download.geofabrik.de/asia/india/delhi-latest.osm.pbf (~30 MB)
- Mumbai: Part of Maharashtra extract
- Bangalore: Part of Karnataka extract

Our existing `fetch_osm_data.py` uses Overpass API (live queries), which also works but is slower. Having the PBF file locally is faster for batch processing.

---

### 3. SRTM Elevation Data (Flood Risk)

| Detail | Value |
|--------|-------|
| **What** | 30m resolution elevation model for India |
| **Used by** | All 3 verticals — `flood_risk_score`, `elevation` |
| **Format** | HGT or GeoTIFF (.hgt / .tif) |
| **Size** | ~50-100 MB per city tile |
| **Download URL** | https://dwtkns.com/srtm30m/ (interactive map) |
| **Alternative** | https://earthexplorer.usgs.gov/ (USGS, free account needed) |
| **Save to** | `data/raw/srtm/` |

**Steps**:
1. Go to https://dwtkns.com/srtm30m/
2. Click on the map tiles covering your target cities:
   - **Delhi**: tiles `N28E076`, `N28E077`
   - **Mumbai**: tiles `N18E072`, `N19E072`
   - **Bangalore**: tiles `N12E077`, `N13E077`
3. Download each `.hgt.zip`, extract the `.hgt` files
4. Place all `.hgt` files in `data/raw/srtm/`

**Tile reference for all initial cities**:

| City | SRTM Tiles Needed |
|------|-------------------|
| Delhi | N28E076, N28E077 |
| Mumbai | N18E072, N19E072 |
| Bangalore | N12E077, N13E077 |

---

### 4. VIIRS Nighttime Lights (Economic Activity Proxy)

| Detail | Value |
|--------|-------|
| **What** | Annual composite nighttime light intensity — proxy for economic activity and income |
| **Used by** | All 3 verticals — `nighttime_light_intensity`, `income_proxy` |
| **Format** | GeoTIFF (.tif) |
| **Size** | ~300 MB for India crop (full global is ~2 GB) |
| **Download URL** | https://eogdata.mines.edu/products/vnl/ |
| **Exact dataset** | VNL V2 → Annual composite → Latest year (2023) → `average_masked` |
| **Save to** | `data/raw/viirs/viirs_india_2023.tif` |

**Steps**:
1. Go to https://eogdata.mines.edu/products/vnl/
2. You need a free EOG account (register with email)
3. Download: VNL V2 → Select latest year → Download "average_masked" tile covering India
4. The global file is huge (~2 GB) — you can clip to India using our processing script (I'll write it)
5. **Alternatively**, if download is too big, I can write a script to fetch just the India bbox via their API

> [!IMPORTANT]
> If you can't download the full global file due to size, just note this and I'll set up an API-based extraction during implementation.

---

## 🟡 IMPORTANT — Enrichment Data (Significantly Improves Quality)

### 5. Census of India 2011 — District/Ward Tables

| Detail | Value |
|--------|-------|
| **What** | Population demographics — age, literacy, employment, workers by category |
| **Used by** | Restaurant + Warehouse — `census_demographics`, `workforce_density` |
| **Format** | Excel/CSV |
| **Size** | ~50 MB total |
| **Download URL** | https://censusindia.gov.in/census.website/data/census-tables |
| **Alternative** | https://data.gov.in/ → search "census 2011" |
| **Save to** | `data/raw/census/` |

**Exact tables to download**:

| Table | What It Contains | URL Hint |
|-------|-----------------|----------|
| **Primary Census Abstract** | Total population, male/female, SC/ST, literates, workers | Search "PCA" on censusindia.gov.in |
| **B-Series (Economic)** | Main workers, marginal workers, by industry | Series B tables |
| **District-level summary** | All metrics at district level | District Census Handbook |

**Steps**:
1. Go to https://censusindia.gov.in/census.website/data/census-tables
2. Select "2011" → State → District level
3. Download "Primary Census Abstract" for each target state:
   - Delhi, Maharashtra (Mumbai), Karnataka (Bangalore)
4. Also grab the district-level economic tables (B-series) if available
5. Save all as-is in `data/raw/census/`

> [!NOTE]
> Census 2011 data is old but it's the most recent official source. We use it as a baseline and adjust with nighttime lights as a recency proxy.

---

### 6. TRAI Telecom Subscriber Data

| Detail | Value |
|--------|-------|
| **What** | District-level internet/mobile subscribers — smartphone penetration proxy |
| **Used by** | Cloud Kitchen — `smartphone_penetration` |
| **Format** | PDF reports (we'll extract tables) or Excel |
| **Size** | ~10-20 MB |
| **Download URL** | https://www.trai.gov.in/release-publication/reports/performance-indicator-reports |
| **Save to** | `data/raw/trai/` |

**Steps**:
1. Go to TRAI website → Reports → Indian Telecom Services Performance Indicator Reports
2. Download the latest quarterly report
3. Look for tables on "Wireless subscribers by service area" and "Internet subscribers"
4. The data is state/circle level — we'll map telecom circles to cities

**Alternative easier source**: https://data.gov.in/ → search "telecom subscribers" — sometimes they have direct CSVs

---

### 7. NHAI / Highway Network Data

| Detail | Value |
|--------|-------|
| **What** | National Highway network shapefiles |
| **Used by** | Warehouse — `highway_access_km`, `freight_corridor_proximity` |
| **Format** | Shapefile (.shp) or GeoJSON |
| **Size** | ~20-50 MB |
| **Source Option A** | OSM already has highway classification (`highway=trunk/motorway`) — **free, no extra download** |
| **Source Option B** | https://gis.nhai.gov.in/ (official but may require registration) |
| **Save to** | `data/raw/nhai/` (only if downloading separately) |

> [!TIP]
> **You can skip this download.** OSM already classifies roads as `motorway`, `trunk`, `primary` etc. We'll extract highway data from the OSM PBF file. Only download from NHAI if you want extra precision.

---

### 8. Indian Railway Stations

| Detail | Value |
|--------|-------|
| **What** | Railway station locations with coordinates |
| **Used by** | Warehouse — `rail_terminal_km` |
| **Format** | CSV |
| **Size** | ~5 MB |
| **Download URL** | https://data.gov.in/ → search "railway stations" |
| **Alternative** | OSM has railway stations tagged — **free, no extra download** |
| **Save to** | `data/raw/railways/` |

> [!TIP]
> **You can skip this too.** OSM has `railway=station` tags. But the data.gov.in CSV is cleaner and more complete.

---

## 🟢 AUTO-GENERATED — We Create These During Implementation

These don't need manual download. Our code generates them:

| Data | How Generated | Used By |
|------|--------------|---------|
| **Grid cells** (500m × 500m) | `grid_builder.py` from city bounding boxes | All |
| **Spatial weights** (Queen contiguity) | `spatial_weights.py` from grid | All |
| **Spatial lags** | `feature_engineering.py` from weights × features | All |
| **OSRM routing data** | Docker container + OSM PBF extract (setup script) | Cloud Kitchen + Warehouse |
| **Isochrones** (15/30 min travel polygons) | OSRM API queries per grid cell | Cloud Kitchen |
| **Synthetic labels** (for demo) | `feature_engineering.py` multi-factor score | All (clearly labeled) |
| **Trained models** (.pkl) | `lgbm_model.py` training pipeline | All |
| **SHAP explainers** | `explainer.py` from trained model | All |
| **GWR coefficients** | `gwr_model.py` from features + spatial data | Restaurant |

---

## OSRM Routing Engine Setup (I'll Handle This)

OSRM (Open Source Routing Machine) gives us **real driving times** instead of Euclidean distance. This is critical for cloud kitchen delivery coverage and warehouse logistics.

**What you need to do**: Just make sure Docker Desktop is installed on your machine.

**What I'll do during implementation**:
1. Download India OSM extract (from the PBF you download in step 2)
2. Set up OSRM Docker container with India road network
3. Pre-compute isochrones and travel time matrices

---

## Priority Download Order

Do these in order — **first 4 are essential**, rest are bonus:

| Priority | Data | Est. Size | Time to Download |
|----------|------|-----------|-----------------|
| **1** 🔴 | WorldPop population raster | ~500 MB | 5-10 min |
| **2** 🔴 | OSM India PBF (or city extracts) | ~1.5 GB (or ~100 MB for 3 cities) | 10-20 min |
| **3** 🔴 | SRTM elevation tiles (3 cities) | ~150 MB | 5 min |
| **4** 🔴 | VIIRS nighttime lights | ~300 MB | 10 min (needs account) |
| **5** 🟡 | Census 2011 tables | ~50 MB | 10 min (website is slow) |
| **6** 🟡 | TRAI telecom data | ~10 MB | 5 min |
| **7** 🟢 | Railway stations CSV | ~5 MB | 2 min (or skip, use OSM) |
| **8** 🟢 | NHAI highways | Skip — use OSM | 0 min |
| | **Total** | **~2.5 GB** | **~45-60 min** |

---

## Quick Reference: Which Data → Which Features → Which Vertical

| Data Source | Features It Powers | 🍽️ Rest. | 🔥 Kitchen | 🏭 Warehouse |
|-------------|-------------------|:---------:|:----------:|:------------:|
| WorldPop | `pop_density`, `pop_density_log` | ✅ | ✅ | ✅ |
| OSM POIs | `restaurant_count`, `competitor_density_1km`, `nearest_competitor_km`, `poi_diversity`, `delivery_competition` | ✅ | ✅ | ❌ |
| OSM Roads | `road_density`, `road_network_quality` | ✅ | ✅ | ✅ |
| OSM Transit | `transit_accessibility` | ✅ | ✅ | ❌ |
| OSM Land Use | `commercial_landuse_pct`, `residential_density`, `industrial_landuse_pct` | ✅ | ✅ | ✅ |
| OSM Buildings | `existing_warehouse_distance` | ❌ | ❌ | ✅ |
| OSRM (from OSM) | `network_travel_time`, `delivery_coverage_15min`, `delivery_coverage_30min`, `highway_access_km`, `coverage_2hr/4hr/24hr` | ✅ | ✅ | ✅ |
| SRTM | `elevation`, `flood_risk_score` | ✅ | ✅ | ✅ |
| VIIRS | `nighttime_light_intensity`, `income_proxy` | ✅ | ✅ | ✅ |
| Census 2011 | `census_demographics`, `workforce_density` | ✅ | ❌ | ✅ |
| TRAI | `smartphone_penetration` | ❌ | ✅ | ❌ |
| Railways (OSM/data.gov) | `rail_terminal_km` | ❌ | ❌ | ✅ |

---

## Checklist (Copy-Paste & Tick Off)

```
[ ] 1. Created data/raw/ folder structure
[ ] 2. Downloaded WorldPop India population raster (.tif)
[ ] 3. Downloaded OSM India PBF (or city extracts)
[ ] 4. Downloaded SRTM tiles for Delhi, Mumbai, Bangalore
[ ] 5. Downloaded VIIRS nighttime lights (or noted for API extraction)
[ ] 6. Downloaded Census 2011 district tables
[ ] 7. Downloaded TRAI telecom report
[ ] 8. Docker Desktop installed (for OSRM)
[ ] 9. All files placed in correct data/raw/ subfolders

Ready to start Milestone 1! 🚀
```
