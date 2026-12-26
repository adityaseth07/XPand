# X-Pand — Multi-Vertical Location Intelligence & Operations Research Platform

**X-Pand** is a full-stack geospatial site-selection, unit-economics, and facility-network optimization platform for Indian cities. Built with **FastAPI**, **SciPy HiGHS (MILP)**, **LightGBM**, **PySAL / mgwr**, and **React 19 + Leaflet**, it supports **three distinct business verticals** across **16 built-in cities plus custom user-drawn bounding boxes**.

> **Honest Validation Notice (`is_model_validated: false`):** X-Pand is a *decision-support and optimization framework*, not a validated predictor of real-world commercial revenue. Current ML target labels are **synthetic**. Every API prediction, UI panel, and exported CSV explicitly discloses feature provenance (`observed`, `public_proxy`, `estimated`, `user_input`, `synthetic`) rather than presenting proxy/synthetic scores as empirical success probabilities. See [`DATA_QUALITY.md`](DATA_QUALITY.md) for the full city-by-city audit.

---

## Business Verticals

Unlike a single-score heatmap, each vertical runs its own feature catalog, financial/cost model, and **mathematically tailored Operations Research optimizer**:

| Vertical | Core Decision | Predictive / Screening Layer | Economics & Cost Model | OR Optimizer Formulation |
| :--- | :--- | :--- | :--- | :--- |
| **Restaurants & Cafes** | Which dine-in sites maximize potential without cannibalizing each other? | LightGBM + Isotonic calibration + Bootstrap 95% CI + Queen spatial lag + GWR | Editable CVP P&L: delivery-share commission only, CMR, break-even revenue & covers/day, deposit ≠ CAPEX, payback (`None` if profit ≤ 0) | **Conflict-Graph BIP** (Maximum Weight Independent Set) with min separation `d_min` |
| **Cloud Kitchens** | Which delivery-only kitchens maximize monthly profit with bounded overlap? | 16 feature specs, 6 cuisine profiles, optional OSRM 15/30-min isochrones (or congestion proxy) | Unambiguous per-order contribution (no double-counting): `AOV − food − pkg − platform fee − rider − other`; break-even & target-profit orders/day | **Profit-Max Overlap BIP** using exact circle-circle lens intersection overlap ≤ `τ` (`PuLP → SciPy HiGHS → Greedy`) |
| **Warehouses & Delivery Hubs** *(Last-Mile · Regional DC · Cold Storage)* | Which hubs minimize total network logistics cost subject to capacity & SLA? | 16 specs incl. SRTM elevation/flood proxy & VIIRS 2024 radiance; subtype-specific weights & speeds | **5-component Total Logistics Cost:** Facility + Inbound + Outbound + Labour (Tier-2 `0.78×` wage) + Inventory holding | **Exact Min-Cost CFLP** (`y_i` open, `x_ij` unique assignment, capacity ≤ `K_i·y_i`, optional unique-demand SLA) via **SciPy HiGHS** |

---

## System Architecture

```mermaid
flowchart LR
    subgraph L1["1. Geospatial Data"]
        WP["WorldPop 100m\n(Delhi)"]
        OSM["OSM Overpass\n(competitors)"]
        SRTM["SRTM 30m DEM\n(elevation / water mask)"]
        VIIRS["VIIRS VNL 2024\n(nightlights urban mask)"]
        OSRM["Optional OSRM\n(OSRM_URL)"]
    end

    subgraph L2["2. Grid & Spatial Layer"]
        GRID["500m Tessellation\n16 cities + custom BBox"]
        MASK["Water / Urban Mask\n+ island pruning"]
        SPAT["PySAL Queen W, Lag\n& GWR (mgwr)"]
    end

    subgraph L3["3. ML & Economics"]
        ML["LightGBM + Isotonic\n+ Bootstrap CI + SHAP"]
        TS["Thompson Sampler\n(experimental bandit)"]
        ECON["Vertical P&L &\n5-Cost Logistics Engine"]
    end

    subgraph L4["4. Exact OR Solvers"]
        BIP["Conflict-Graph &\nOverlap Profit BIP"]
        CFLP["Min-Cost CFLP\n(SciPy HiGHS MILP)"]
    end

    subgraph L5["5. API & Web UI"]
        API["FastAPI REST API\n+ /report CSV/JSON"]
        UI["React 19 + Leaflet\n(Canvas, Unified SSOT)"]
    end

    L1 --> L2 --> L3 --> L4 --> L5
    L3 -.-> API
    L5 --> API --> UI
```

### Core Mathematical Formulations

#### 1. Warehouse Min-Cost CFLP (`src/verticals/warehouse/optimizer.py`)

```math
\min_{y,\,x}\quad \sum_i F_i y_i + \sum_i \sum_j \bigl(c_{ij}^{\text{out}} + c_i^{\text{in}}\bigr) D_j^{\text{mo}} x_{ij}
```

```math
\text{s.t.}\quad
\sum_i x_{ij} = 1 \;\;\forall j, \quad
x_{ij} \le y_i \;\;\forall i,j, \quad
\sum_j D_j^{\text{day}} x_{ij} \le K_i y_i \;\;\forall i, \quad
\sum_i y_i \le P, \quad
y_i,\, x_{ij} \in \{0,1\}
```

All **5 Total Logistics Cost components** are included identically in both the objective and the returned `HubDetail`:
- **Fixed terms** rolled into $`F_{i}`$: facility cost (rent, utilities, maintenance, cold-storage refrigeration) + labour cost + inventory holding cost.
- **Variable transport terms**: outbound last-mile cost ($`c_{ij}^{\text{out}} D_{j}^{\text{mo}}`$) + inbound linehaul cost ($`c_{i}^{\text{in}} D_{j}^{\text{mo}}`$).

Optional unique-demand SLA constraint (each demand cluster $`j`$ counted at most once):

```math
\sum_i \sum_{j:\, t_{ij} \le T_{\max}} D_j^{\text{day}} x_{ij} \;\ge\; \gamma_{\text{SLA}} \sum_j D_j^{\text{day}}
```

where $`K_{i}`$ is daily hub capacity, $`P`$ maps to `max_warehouses`, $`T_{\max}`$ to `max_delivery_hours`, and $`\gamma_{\text{SLA}}`$ to `target_coverage_pct`.

#### 2. Cloud Kitchen Overlap BIP (`src/verticals/cloud_kitchen/optimizer.py`)

```math
\max_{x}\quad \sum_{i \in E} \pi_i x_i
\qquad \text{s.t.}\quad
\sum_{i \in E} x_i \le B, \quad
x_i + x_j \le 1 \;\;\forall (i,j) \in C_{\tau}, \quad
x_i \in \{0,1\}
```

where $`\pi_{i}`$ is expected monthly operating profit, $`E = \{i : \pi_{i} \ge \pi_{\min}\}`$ (`min_monthly_profit`), $`B`$ maps to `max_kitchens`, and $`C_{\tau}`$ contains every pair whose exact equal-circle delivery-zone overlap fraction exceeds $`\tau`$ (`max_overlap_pct`). Solved via version-safe PuLP → **SciPy HiGHS** → labeled greedy fallback.

#### 3. Restaurant Conflict-Graph BIP (`src/bip_optimizer.py`)

```math
\max_{x}\quad \sum_{i \in E} \hat{p}_i x_i
\qquad \text{s.t.}\quad
\sum_{i \in E} x_i \le B, \quad
x_i + x_j \le 1 \;\;\forall (i,j) \in C_{d}, \quad
x_i \in \{0,1\}
```

where $`\hat{p}_{i}`$ is the calibrated profitability score, $`E = \{i : \hat{p}_{i} \ge p_{\min}\}`$ (`min_prob_threshold`), $`B`$ maps to `max_hubs`, and $`C_{d}`$ contains pairs with Haversine distance $`d_{\text{hav}}(i,j) < d_{\min}`$ (`min_separation_km`), indexed with `BallTree`.

---

## Key Features

- **16 Built-in Indian Cities + Custom Bounding Box:** Delhi NCR, Mumbai, Bangalore, Hyderabad, Chennai, Pune, Kolkata, Ahmedabad, Jaipur, Lucknow, Chandigarh, Kochi, Indore, Bhopal, Coimbatore, and Jalandhar — plus `POST /cities/custom` (up to `1.2° × 1.2°`).
- **Satellite Physical Masking (`src/city_grids.py`):** Uses SRTM (`>0 m`) water masking (Mumbai: `5,607 → 3,643` cells after removing 1,652 water + 300 non-urban + 12 stray specks) and clipped VIIRS 2024 nighttime-lights urban masking across non-Delhi cities (Bangalore: `3,764` cells) with connected-component island pruning.
- **5-Tier Data Provenance Taxonomy (`src/verticals/base.py`):** Every feature is tagged `observed`, `public_proxy`, `estimated`, `user_input`, or `synthetic`, surfacing a `DataConfidenceReport` on predictions, UI cards, and exported reports.
- **Single Source of Truth (SSOT):** After running `Optimize network`, the map popup, right sidebar (`CellDetail`), side-by-side comparison modal (`ComparePanel`), and downloaded CSV/JSON (`/report`) all bind to the exact same `solver_allocation` object — stamped with `run_id`, `source_mode` (`solver_allocation` vs `baseline_estimate`), `assigned_zones`, `avg_distance_km`, and `solver_engine`.
- **Calibration Transparency:** Consistent `[0.005, 0.995]` probability clipping across `/predict` and `/top`, deterministic secondary demand tie-breaking, and explicit `tied` badges when isotonic regression saturates at the ceiling.
- **Graceful Python 3.14 / Missing-`numba` Handling:** `api/model_loader.py` exposes `shap_available` and `shap_status_reason` on `GET /status` instead of crashing or fabricating SHAP attributions.

---

## Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Backend API** | Python 3.12 (recommended), FastAPI, Uvicorn, Gunicorn, Pydantic v2 |
| **Operations Research** | SciPy HiGHS (`scipy.optimize.milp`), PuLP (v2/v3/v4-safe helper in vertical optimizers) |
| **Spatial & Raster** | GeoPandas, Shapely, PySAL (`libpysal`), `mgwr`, scikit-learn `BallTree`, optional `rasterio` |
| **ML & Uncertainty** | LightGBM, scikit-learn (Isotonic Calibration, Stratified CV), `imbalanced-learn` (SMOTE), SHAP, Bootstrap CI |
| **Frontend** | React 19, TypeScript, Vite 8, Tailwind CSS, Leaflet (HTML5 Canvas), Recharts, Framer Motion, Radix UI |
| **Deployment** | Render (`render.yaml`), Vercel (`frontend/vercel.json`), Docker (`Dockerfile`, `docker-compose.simple.yml`) |

---

## Local Setup

> **Recommended Python:** `3.12.9` (pinned in `.python-version`) or `3.13`. On Python `3.14`, `numba`/`shap` wheels may be missing (handled gracefully at startup) and `pulp 4.x` does not bundle CBC binaries (Cloud Kitchen & Warehouse optimizers automatically use SciPy HiGHS).

### 1. Clone & Install Backend

```bash
git clone https://github.com/adityaseth07/XPand.git
cd XPand
python -m venv .venv
# Windows: .venv\Scripts\activate   |   macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

*(Optional for VIIRS GeoTIFF clipping: `pip install rasterio>=1.3.0`)*

### 2. Install Frontend

```bash
cd frontend
npm install
cd ..
```

### 3. Run Both Servers

**Terminal 1 — FastAPI Backend (`http://localhost:8000`):**
```bash
python -m uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload
```

**Terminal 2 — React / Vite Frontend (`http://localhost:5173`):**
```bash
cd frontend
npm run dev
```

Vite proxies `/api/*` requests directly to `http://localhost:8000/*`. Interactive Swagger docs are available at `http://localhost:8000/docs`.

### Optional Environment Variables

| Variable | Purpose |
| :--- | :--- |
| `OSRM_URL` | Base URL of a self-hosted OSRM instance for real road-network travel times & 15/30-min cloud-kitchen isochrones (defaults to congestion-adjusted detour proxy when unset). |
| `PORT` | Server port used by Render / Procfile (`uvicorn api.main:app --host 0.0.0.0 --port $PORT`). |

---

## API Reference

| Method & Path | Description |
| :--- | :--- |
| `GET /health` | Health check |
| `GET /status` | Model load status, cache info, and `shap_available` / `shap_status_reason` |
| `GET /verticals` | List registered verticals (`restaurant`, `cloud_kitchen`, `warehouse`) and feature provenance specs |
| `GET /cities` | List built-in (16) and custom cities with coverage tiers |
| `POST /cities/custom` | Create a custom city grid from a bounding box (max `1.2° × 1.2°`) |
| `GET /grid?city=<key>` | Retrieve masked 500 m GeoJSON grid cells |
| `POST /predict` | Single-location score, CI, SHAP drivers (if available), economics & `DataConfidenceReport` |
| `POST /batch` | Batch cell scoring for heatmap overlays |
| `POST /economics` | Standalone vertical unit-economics / Total Logistics Cost calculator |
| `POST /optimize` | Run vertical-specific optimizer (returns `run_id`, selected sites, `hub_details`, `allocation_arcs`) |
| `GET /top` / `GET /top_n` | Top-ranked cells with calibration clipping & tie metadata |
| `GET /geocode` / `GET /search` | Reverse & forward geocoding helpers |
| `POST /report` | Export audited CSV / JSON report (overrides rows with active `solver_allocations` when provided) |

---

## Hosting & Deployment

The recommended setup matches the included config files: **FastAPI backend on Render** + **React/Vite frontend on Vercel**.

### Backend (Render)
1. Connect `https://github.com/adityaseth07/XPand` to [Render](https://render.com) as a **Blueprint** (reads `render.yaml`, Python `3.12.9`).
2. Copy the deployed backend URL (e.g., `https://your-xpand-api.onrender.com`) and verify `/health` and `/status`.
3. Note: raw SRTM/VIIRS rasters are gitignored, so hosted instances run cleanly without them (using fallback city bounds/proxies) unless attached via a persistent disk.

### Frontend (Vercel)
1. `frontend/vercel.json` proxies `/api/*` to `https://xpand-f1m0.onrender.com/:path*` (replace if you deploy your own backend).
2. Import the repo in [Vercel](https://vercel.com), set **Root Directory** to `frontend`, Framework **Vite**, Build Command `npm run build`, Output Directory `dist`, and deploy.

### Alternative — Single Docker Container
```bash
docker build -t xpand .
docker run -p 8000:8000 xpand
```

---

## Project Structure

```text
XPand/
├── api/
│   ├── main.py                  # FastAPI routes, lifespan & optimizer wiring
│   ├── model_loader.py          # Joblib loader with safe optional SHAP fallback
│   ├── report.py                # Audited CSV/JSON report builder (SSOT + provenance)
│   └── schemas.py               # Pydantic v2 request/response schemas
├── src/
│   ├── city_grids.py            # 16 city configs, custom BBox, SRTM/VIIRS masking
│   ├── bip_optimizer.py         # Restaurant Conflict-Graph BIP (PuLP)
│   ├── lgbm_model.py            # LightGBM + SMOTE + Isotonic + Bootstrap CI
│   ├── gwr_model.py             # Geographically Weighted Regression (mgwr)
│   ├── spatial_weights.py       # PySAL Queen contiguity matrix & spatial lags
│   ├── explainer.py             # SHAP TreeExplainer wrapper
│   ├── thompson_sampling.py     # Experimental Beta-Bernoulli cold-start bandit
│   └── verticals/
│       ├── base.py              # DataProvenance, FeatureSpec, DataConfidenceReport
│       ├── registry.py          # 3-vertical registry
│       ├── restaurant/          # features.py, economics.py, optimizer.py
│       ├── cloud_kitchen/       # features.py, economics.py, optimizer.py (HiGHS)
│       └── warehouse/           # features.py, economics.py, optimizer.py (CFLP HiGHS)
├── frontend/
│   ├── vercel.json              # Vercel SPA + /api/* rewrite proxy
│   └── src/components/          # Map, Controls, Economics, ComparePanel, CustomCityModal
├── scripts/                     # Geo download, SRTM/VIIRS extraction, data-quality report
├── data/processed/              # Delhi processed GeoJSON/PKL + geo enrichment summary
├── models/                      # Persisted LightGBM, GWR, weights & SHAP artifacts
├── DATA_QUALITY.md              # Auto-generated city & feature provenance audit
├── DATA_CHECKLIST.md            # External dataset sources & setup checklist
├── TRANSFORMATION_PLAN.md       # Multi-vertical architecture design notes
├── render.yaml                  # Render backend deployment blueprint
└── Dockerfile                   # Multi-stage backend + frontend container build
```

---

## Known Limitations & Roadmap

- **Synthetic outcome labels (`is_model_validated: false`):** Real outlet sales, order histories, and freight logs are needed to empirically validate predictions.
- **Legacy model caveats:** The persisted `models/lgbm_model.pkl` expects 10 features (8 from `features.pkl` + 2 GWR features, pickled under `scikit-learn 1.8.0`), uses `lag_profitable` (neighbor-label leakage risk), and stacks `SMOTE` with `scale_pos_weight`. Planned fix: drop `lag_profitable`, move SMOTE inside CV folds, and adopt Spatial Block CV.
- **Restaurant BIP on Python 3.14:** `src/bip_optimizer.py` still uses PuLP v2/v3 syntax; porting it to the SciPy HiGHS pattern used by Cloud Kitchen & Warehouse is next on the backlog.
- **Non-Delhi data & routing:** Only Delhi NCR has local WorldPop + OSM competitors; adding OSMnx extracts, official municipal ward shapefiles (MCD/BMC/BBMP), and self-hosted OSRM matrices are the top data upgrades.
- **Research extensions:** Two-stage stochastic CFLP (demand & flood scenarios), Benders decomposition for cell-level networks, decision-focused training (`SPO+`), and live reward feedback for Thompson Sampling.
