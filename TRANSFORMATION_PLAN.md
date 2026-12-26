# X-Pand Final Implementation Plan (Revised)

> Incorporates all review feedback. Corrected economics, proper optimization formulations, real data sources identified, data provenance enforced, milestone-based timeline.

---

## Data Strategy: Real + Proxy + User Input

### Available Real Data Sources for India (Free/Open)

| Data Need | Real Source | Coverage | Quality | How to Integrate |
|-----------|-----------|----------|---------|-----------------|
| **Population density** | [WorldPop](https://www.worldpop.org/) 100m raster | All India | ⭐⭐⭐⭐ High | Already integrated — download GeoTIFF, aggregate to grid cells via `rasterstats` |
| **Population (official)** | [Census of India 2011](https://censusindia.gov.in/) ward/district tables | All India | ⭐⭐⭐⭐ High | Download CSV tables, spatial join ward boundaries to grid cells |
| **Restaurants/Cafes/POIs** | [OpenStreetMap](https://www.openstreetmap.org/) via Overpass API | All India (urban coverage good) | ⭐⭐⭐ Medium | Already integrated — `osmnx.features_from_bbox()` |
| **Road network + travel times** | OSM + [OSRM](http://project-osrm.org/) (self-hosted routing engine) | All India | ⭐⭐⭐⭐ High | OSRM gives actual driving times, not Euclidean distance |
| **Transit stops** | OpenStreetMap | Major cities | ⭐⭐⭐ Medium | Already integrated |
| **Land use / zoning** | OSM `landuse` tags + [ISRO Bhuvan LULC](https://bhuvan.nrsc.gov.in/) | All India | ⭐⭐⭐ Medium | OSM tags: residential/commercial/industrial; ISRO for satellite-derived |
| **Elevation / flood risk** | [SRTM DEM](https://earthexplorer.usgs.gov/) 30m + [ISRO flood maps](https://bhuvan.nrsc.gov.in/) | All India | ⭐⭐⭐⭐ High | Low-lying areas = higher flood risk |
| **Nighttime lights (economic proxy)** | [VIIRS/DMSP](https://eogdata.mines.edu/products/vnl/) | Global | ⭐⭐⭐ Medium | Proxy for economic activity / urbanization intensity |
| **Demographics (age, education, employment)** | Census 2011 district/ward tables | All India | ⭐⭐⭐ Medium (dated) | Join district boundaries to grid |
| **Income proxy** | RBI district-level banking data + NSSO consumption surveys | District level | ⭐⭐ Low-Medium | Coarse but real; supplement with nighttime lights |
| **Internet / smartphone** | TRAI telecom subscriber data (district level) | All India | ⭐⭐⭐ Medium | Real subscriber counts per district |
| **Highway / freight corridors** | [NHAI GIS](https://gis.nhai.gov.in/) + OSM `highway=trunk/motorway` | All India | ⭐⭐⭐⭐ High | OSM highway classification + NHAI shapefiles |
| **Railway stations** | [Indian Railways open data](https://data.gov.in/) + OSM | All India | ⭐⭐⭐⭐ High | Station locations with coordinates |
| **Industrial areas** | OSM `landuse=industrial` + state MIDC/GIDC records | Major cities | ⭐⭐ Medium | OSM coverage varies; supplement with state govt data |

### What Has No Free Public Source (Must Be User Input or Estimated)

| Data Need | Why No Public Source | Our Approach |
|-----------|---------------------|--------------|
| **Commercial rent** | Private market data (99acres, MagicBricks) | **Estimated** from city tier + centrality + land use; user can override |
| **Actual restaurant sales** | Proprietary business data | **User assumption** input; model predicts demand index, not actual revenue |
| **Food delivery order volumes** | Platform-proprietary (Swiggy/Zomato) | **Estimated** from population + smartphone + income proxy; user can override |
| **Kitchen infrastructure quality** | No public database | **User assumption** checkbox/rating input |
| **Warehouse capacity / costs** | Company-specific | **User assumption** input with sensible defaults |
| **Competitor ratings/reviews** | Google Places API (paid beyond free tier) | **Estimated** from OSM density as proxy; optional Google API key |

### Data Provenance Rule

> [!IMPORTANT]
> **Every feature in the system gets a provenance tag.** The UI shows this transparently.

```python
class DataProvenance(str, Enum):
    OBSERVED = "observed"          # Direct measurement (WorldPop raster, OSM POI count)
    PUBLIC_PROXY = "public_proxy"  # Real data used as proxy (nighttime lights → income)
    ESTIMATED = "estimated"        # Derived from other features (predicted footfall)
    USER_ASSUMPTION = "user_input" # User-provided (rent, margin, fixed costs)
    SYNTHETIC = "synthetic"        # Generated for demo/testing only
```

The dashboard will display a **data confidence indicator** per prediction:
- 🟢 **High confidence**: >70% of features are Observed or Public Proxy
- 🟡 **Moderate confidence**: 50-70% are Observed/Proxy
- 🔴 **Low confidence**: <50% are Observed/Proxy (heavy synthetic)

---

## Corrected Economic Models

### Restaurant & Cafe Economics

**What the ML model predicts** (from features):
- `demand_index`: Relative demand score for the location (not actual footfall)
- `profitability_probability`: P(location achieves target profit within 6 months)

**What the economics engine calculates** (from model output + user inputs):

```
┌─────────────────────────────────────────────────────────────┐
│  MODEL OUTPUT (ML)              USER INPUTS (configurable)  │
│  ─────────────────              ──────────────────────────── │
│  • demand_index                 • Monthly rent (₹)          │
│  • competition_pressure         • Seating capacity           │
│  • profitability_probability    • Operating hours/day        │
│  • SHAP drivers                 • Avg bill value (₹)        │
│                                 • Food cost % (default 35%) │
│                                 • Staff cost (₹/month)      │
│                                 • Utilities (₹/month)       │
│                                 • Setup investment (₹)      │
│                                 • Expected daily covers     │
└─────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────┐
│  FINANCIAL PROJECTIONS                                      │
│                                                             │
│  Monthly Revenue = daily_covers × 30 × avg_bill_value      │
│                                                             │
│  Variable Costs = revenue × (food_cost% + packaging%)      │
│                                                             │
│  Contribution = Revenue - Variable Costs                    │
│                                                             │
│  Contribution Margin Ratio = Contribution / Revenue         │
│                                                             │
│  Fixed Costs = rent + staff + utilities + misc              │
│                                                             │
│  Monthly Operating Profit = Contribution - Fixed Costs      │
│                                                             │
│  Break-even Revenue = Fixed Costs / Contribution Margin %   │
│                                                             │
│  Break-even Covers/Day = Break-even Revenue / (30 × ABV)    │
│                                                             │
│  Payback Period = Setup Investment / Monthly Cash Flow       │
│  (shown as "N/A" if monthly cash flow ≤ 0)                 │
│                                                             │
│  ⚠️ All projections use YOUR assumptions + model estimates  │
│  ⚠️ The model estimates demand potential, not guarantees    │
└─────────────────────────────────────────────────────────────┘
```

> [!WARNING]
> **Key correction from review**: Revenue, operating profit, cash flow and return on investment are kept **distinct**. Break-even is properly defined as `Fixed Costs / Contribution Margin Ratio`. Payback period shows "N/A — negative cash flow under these assumptions" when profit is negative, instead of a misleading number.

---

### Cloud Kitchen Economics

**ML model predicts**:
- `order_demand_index`: Relative delivery demand score
- `delivery_coverage_score`: Reachable population within delivery time windows
- `profitability_probability`: P(kitchen achieves target profit)

**Economics engine calculates** (corrected contribution formula):

$$\text{Contribution per order} = \text{AOV} - \text{Food \& packaging cost} - \text{Platform fees} - \text{Delivery cost borne by outlet} - \text{Other variable costs}$$

$$\text{Break-even orders/day} = \frac{\text{Monthly fixed costs}}{30 \times \text{Contribution per order}}$$

$$\text{Monthly operating profit} = (\text{Orders/day} \times 30 \times \text{Contribution/order}) - \text{Fixed costs}$$

> [!IMPORTANT]
> **Key correction**: Contribution margin is defined **unambiguously** — each cost component is listed separately. No double-counting of rider costs or platform commissions.

**User-configurable inputs for Cloud Kitchen**:

| Input | Default | Description |
|-------|---------|-------------|
| Average order value | ₹300 | Expected AOV for their cuisine |
| Food & packaging cost % | 35% | As % of AOV |
| Platform commission % | 25% | Swiggy/Zomato take rate |
| Delivery cost per order | ₹40 | If borne by kitchen (not customer) |
| Monthly rent | ₹50,000 | Kitchen space rent |
| Staff cost | ₹80,000 | Monthly salaries |
| Utilities + equipment | ₹30,000 | Gas, electricity, maintenance |
| Target monthly profit | ₹1,00,000 | Their minimum acceptable profit |
| Cuisine type | North Indian | Affects demand matching |
| Max delivery radius | 5 km | Service area constraint |

---

### Warehouse Economics — Corrected Formulation

**The optimization is fundamentally different**: minimize total network cost, not maximize a score.

#### Decision Variables
- $y_i = 1$ if warehouse opens at candidate site $i$
- $x_{ij} = 1$ if demand cell $j$ is assigned to warehouse $i$

#### Objective
$$\min \left( \sum_i F_i \cdot y_i + \sum_i \sum_j c_{ij} \cdot D_j \cdot x_{ij} \right)$$

Where:
- $F_i$ = fixed monthly cost of operating warehouse at site $i$ (rent + staff + utilities)
- $c_{ij}$ = variable transport cost per unit from warehouse $i$ to demand cell $j$
- $D_j$ = demand volume in cell $j$

#### Constraints
$$\sum_i x_{ij} = 1 \quad \forall j \quad \text{(every demand cell assigned to exactly one warehouse)}$$

$$x_{ij} \le y_i \quad \forall i,j \quad \text{(can only assign to open warehouses)}$$

$$\sum_j D_j \cdot x_{ij} \le K_i \cdot y_i \quad \forall i \quad \text{(capacity constraint)}$$

$$|S| \le \text{max\_warehouses} \quad \text{(budget constraint)}$$

$$\text{Coverage: } \frac{\sum_j D_j \cdot \mathbb{1}[t_{ij} \le T_{\max}]}{\sum_j D_j} \ge \text{target\_coverage\_pct}$$

> [!IMPORTANT]
> **Key correction from review**: No minimum separation by default for warehouses — two nearby facilities may be justified by demand/capacity. Coverage counts each demand cell **exactly once** (no double-counting). Service levels are explicit time-based constraints.

**User-configurable warehouse inputs**:

| Input | Default | Description |
|-------|---------|-------------|
| Max warehouses | 5 | Budget constraint |
| Capacity per warehouse | 10,000 orders/day | Throughput limit |
| Target coverage % | 85% | Demand that must be reachable |
| Max delivery time | 4 hours | Service level constraint |
| Monthly facility budget | ₹5L/warehouse | Rent + operations cap |
| Warehouse type | Last-mile hub | Affects feature weights |

---

## Revised Feature Tables with Data Provenance

### Restaurant & Cafe Features (18 features)

| # | Feature | Provenance | Source | Notes |
|---|---------|-----------|--------|-------|
| 1 | `pop_density` | 🟢 Observed | WorldPop 100m raster | Aggregated to 500m cell |
| 2 | `pop_density_log` | 🟢 Observed | Derived: ln(1 + pop_density) | |
| 3 | `census_demographics` | 🟢 Observed | Census 2011 ward tables | Age distribution, literacy, employment |
| 4 | `restaurant_count` | 🟢 Observed | OSM Overpass API | Direct POI count |
| 5 | `competitor_density_1km` | 🟢 Observed | OSM spatial query | 1km buffer count |
| 6 | `nearest_competitor_km` | 🟢 Observed | OSM nearest-neighbor | Euclidean distance |
| 7 | `market_saturation` | 🟡 Public Proxy | restaurant_count / pop_density | Proxy for supply-demand balance |
| 8 | `opportunity_gap` | 🟡 Public Proxy | High pop + low competition | Derived index |
| 9 | `poi_diversity` | 🟢 Observed | OSM: Shannon diversity of POI categories | Catchment character |
| 10 | `road_density` | 🟢 Observed | OSM road network edges / cell area | |
| 11 | `transit_accessibility` | 🟢 Observed | OSM transit stops (normalized) | |
| 12 | `network_travel_time` | 🟢 Observed | OSRM: median driving time to demand centres | **Real routing, not Euclidean** |
| 13 | `commercial_landuse_pct` | 🟢 Observed | OSM `landuse=commercial/retail` area % | Office/shopping proxy |
| 14 | `nighttime_light_intensity` | 🟡 Public Proxy | VIIRS satellite | Economic activity proxy |
| 15 | `income_proxy` | 🟡 Public Proxy | Nighttime lights × census employment | Regional income estimate |
| 16 | `flood_risk_score` | 🟢 Observed | SRTM DEM elevation + ISRO flood zones | Low elevation = higher risk |
| 17 | `lag_profitable` | 🔵 Estimated | Spatial lag of target label | Queen contiguity |
| 18 | `lag_pop_density` | 🟢 Observed | Spatial lag of pop_density | Queen contiguity |

**Target variable**: `profitability_probability` — trained on synthetic labels for demo, clearly labeled. When real outlet performance data becomes available, retrain on observed outcomes.

### Cloud Kitchen Features (16 features)

| # | Feature | Provenance | Source |
|---|---------|-----------|--------|
| 1 | `pop_density` | 🟢 Observed | WorldPop |
| 2 | `residential_density` | 🟢 Observed | OSM `landuse=residential` area % |
| 3 | `commercial_density` | 🟢 Observed | OSM `landuse=commercial` area % |
| 4 | `delivery_coverage_15min` | 🟢 Observed | OSRM isochrone: population within 15-min drive |
| 5 | `delivery_coverage_30min` | 🟢 Observed | OSRM isochrone: population within 30-min drive |
| 6 | `road_network_quality` | 🟢 Observed | OSM road density + highway classification |
| 7 | `delivery_competition` | 🟢 Observed | OSM: restaurants/kitchens within 3km |
| 8 | `smartphone_penetration` | 🟡 Public Proxy | TRAI telecom data (district level) |
| 9 | `income_proxy` | 🟡 Public Proxy | Nighttime lights × census data |
| 10 | `congestion_index` | 🔵 Estimated | Road density inverse × population (proxy) |
| 11 | `restaurant_density` | 🟢 Observed | OSM restaurant count per km² |
| 12 | `transit_accessibility` | 🟢 Observed | OSM transit stops |
| 13 | `poi_diversity` | 🟢 Observed | OSM Shannon diversity |
| 14 | `flood_risk_score` | 🟢 Observed | SRTM + ISRO |
| 15 | `lag_order_demand` | 🔵 Estimated | Spatial lag of demand index |
| 16 | `lag_delivery_coverage` | 🟢 Observed | Spatial lag of 15min coverage |

### Warehouse Features (18 features)

| # | Feature | Provenance | Source |
|---|---------|-----------|--------|
| 1 | `demand_density` | 🟡 Public Proxy | Pop density × nighttime lights (consumption proxy) |
| 2 | `highway_access_km` | 🟢 Observed | OSRM: driving time to nearest NH/SH |
| 3 | `freight_corridor_proximity` | 🟢 Observed | Distance to NHAI corridors / OSM trunk roads |
| 4 | `rail_terminal_km` | 🟢 Observed | OSM/data.gov.in railway stations |
| 5 | `industrial_landuse_pct` | 🟢 Observed | OSM `landuse=industrial` area % |
| 6 | `road_network_quality` | 🟢 Observed | OSM classified road density |
| 7 | `workforce_density` | 🟡 Public Proxy | Census 2011 working-age population |
| 8 | `coverage_2hr` | 🟢 Observed | OSRM: % of regional demand within 2hr drive |
| 9 | `coverage_4hr` | 🟢 Observed | OSRM: % of regional demand within 4hr drive |
| 10 | `coverage_24hr` | 🟢 Observed | OSRM: % of regional demand within 24hr drive |
| 11 | `electricity_reliability` | 🟡 Public Proxy | District-level power supply hours (CEA data) |
| 12 | `elevation` | 🟢 Observed | SRTM DEM |
| 13 | `flood_risk_score` | 🟢 Observed | SRTM + ISRO flood maps |
| 14 | `existing_warehouse_distance` | 🟢 Observed | OSM `building=warehouse/industrial` |
| 15 | `pop_density` | 🟢 Observed | WorldPop (last-mile demand proxy) |
| 16 | `nighttime_light_intensity` | 🟡 Public Proxy | VIIRS (economic activity) |
| 17 | `lag_demand_density` | 🟡 Public Proxy | Spatial lag |
| 18 | `lag_coverage_4hr` | 🟢 Observed | Spatial lag |

---

## Architecture: Separation of Responsibilities

> **Key correction**: ML model, economics engine, optimizer, and explainer are **separate modules** with clear boundaries.

```mermaid
flowchart TD
    subgraph "Data Layer"
        D1["Real Data\nWorldPop, OSM, Census,\nOSRM, VIIRS, SRTM"]
        D2["User Inputs\nRent, margins, costs,\ncapacity, targets"]
    end

    subgraph "ML Layer — Predicts outcomes from features"
        M1["LightGBM\n(per vertical)"]
        M2["GWR\n(spatial coefficients)"]
        M3["Thompson Sampling\n(cold-start, only with\nreal feedback loop)"]
        M4["SHAP\n(explains ML prediction)"]
    end

    subgraph "Economics Layer — Converts outcomes to financials"
        E1["Restaurant Economics\nRevenue, costs, break-even"]
        E2["Cloud Kitchen Economics\nContribution, profit, payback"]
        E3["Warehouse Economics\nTotal logistics cost model"]
    end

    subgraph "Optimizer Layer — Selects network of sites"
        O1["Restaurant BIP\nmax Σ p_profit × w"]
        O2["Kitchen BIP\nmax Σ monthly_profit"]
        O3["Warehouse FLP\nmin Σ(F_i·y_i + c_ij·D_j·x_ij)"]
    end

    subgraph "Presentation Layer"
        P1["Dashboard + Map\n+ Data Confidence Badge"]
    end

    D1 --> M1
    D1 --> M2
    M1 --> E1
    M1 --> E2
    M1 --> M4
    D2 --> E1
    D2 --> E2
    D2 --> E3
    E1 --> O1
    E2 --> O2
    D1 --> E3
    E3 --> O3
    O1 --> P1
    O2 --> P1
    O3 --> P1
    M4 --> P1
    M3 -.->|"only when real\nfeedback exists"| M1
```

---

## UI Transparency Features

### Data Confidence Badge (per prediction)

Every prediction card in the dashboard shows:

```
┌──────────────────────────────────────────────┐
│  Cell DL_00472                    📍 28.63°N │
│                                              │
│  Profitability: 78.2%    [██████████░░] 78%  │
│  Recommendation: OPEN                        │
│                                              │
│  ┌──────────────────────────────────────────┐ │
│  │ 📊 Data Confidence: MODERATE            │ │
│  │ • 11/18 features from real data         │ │
│  │ • 4 features from public proxies        │ │
│  │ • 3 features estimated                  │ │
│  │                                         │ │
│  │ ⚠️ Model trained on synthetic labels    │ │
│  │ Predictions reflect pattern-based       │ │
│  │ estimates, not validated business        │ │
│  │ outcomes.                               │ │
│  └──────────────────────────────────────────┘ │
│                                              │
│  💰 Financial Projections (YOUR assumptions) │
│  Revenue: ₹12.4L/mo  |  Costs: ₹8.1L/mo    │
│  Operating Profit: ₹4.3L/mo                 │
│  Payback: 6.5 months                        │
│  Break-even: ₹6.2L/mo revenue               │
│  [Edit assumptions ✏️]                       │
└──────────────────────────────────────────────┘
```

### City Data Status Badges

```
Delhi        🟢 Full Coverage    (real pop + OSM + routing)
Mumbai       🟢 Full Coverage    (real pop + OSM + routing)
Bangalore    🟢 Full Coverage    (real pop + OSM + routing)
Jaipur       🟡 Partial Coverage (real pop + OSM, no routing)
Jalandhar    🟠 Basic Coverage   (real pop, limited OSM)
Custom City  🔴 Grid Only        (population + road network)
```

---

## Implementation Milestones

### Milestone 1: Restaurant Decision Engine
> Upgrade existing model into a credible location + financial analysis tool.

| Task | What Changes | Key Files |
|------|-------------|-----------|
| **1.1** Multi-vertical architecture + registry | Business type configs, base classes, directory restructure | New: `src/verticals/registry.py`, `src/verticals/base.py` |
| **1.2** Set up OSRM routing engine | Docker container, self-hosted India extract | New: `scripts/setup_osrm.sh` |
| **1.3** Integrate real data sources | WorldPop (keep), Census 2011, VIIRS nightlights, SRTM DEM | Modified: `src/data_fetchers/` |
| **1.4** Replace synthetic features with real ones | 14/18 features from observed/proxy data | New: `src/verticals/restaurant/features.py` |
| **1.5** Build economics engine (user-configurable) | Separate from ML model; proper break-even/payback | New: `src/verticals/restaurant/economics.py` |
| **1.6** Add data provenance system | Every feature tagged; confidence badge in UI | New: `src/verticals/base.py` |
| **1.7** Update API schemas | `business_type`, `economic_params`, `data_confidence` | Modified: `api/schemas.py`, `api/main.py` |
| **1.8** Homepage business type selector | 3 cards: Restaurant, Cloud Kitchen, Warehouse | Modified: `frontend/src/pages/HomePage.tsx` |
| **1.9** Update CellDetail component | Show economics, confidence badge, "Edit assumptions" | Modified: `frontend/src/components/dashboard/CellDetail.tsx` |
| **1.10** User economics input panel | Editable rent, margins, costs per vertical | New: `frontend/src/components/dashboard/EconomicsPanel.tsx` |
| **1.11** Retrain model on real features | New feature set, keep synthetic labels (marked clearly) | Modified: `src/lgbm_model.py` |
| **1.12** Validate on 3 cities | Delhi, Mumbai, Bangalore with documented data quality | New: `validate_cities.py` |

### Milestone 2: Cloud Kitchen MVP
> Delivery-focused model with unit economics and OSRM-based coverage.

| Task | What Changes |
|------|-------------|
| **2.1** Build cloud kitchen feature pipeline | OSRM isochrones for delivery coverage, delivery competition | New: `src/verticals/cloud_kitchen/features.py` |
| **2.2** Build delivery economics engine | Contribution per order (unambiguous), break-even orders/day | New: `src/verticals/cloud_kitchen/economics.py` |
| **2.3** Build kitchen-specific optimizer | Maximize monthly profit, delivery overlap constraints | New: `src/verticals/cloud_kitchen/optimizer.py` |
| **2.4** Add isochrone visualization | 15/30 min delivery radius polygons on map | Modified: `frontend/src/components/map/CityMap.tsx` |
| **2.5** Dashboard vertical-aware controls | Different sliders/inputs per business type | Modified: `frontend/src/components/dashboard/ControlsCard.tsx` |
| **2.6** Cloud kitchen specific CellDetail | Orders/day, contribution, profit, break-even orders | Modified: `frontend/src/components/dashboard/CellDetail.tsx` |

### Milestone 3: Warehouse Optimization
> Facility location-allocation with proper demand assignment.

| Task | What Changes |
|------|-------------|
| **3.1** Build warehouse feature pipeline | Highway access, freight corridors, industrial land, coverage via OSRM | New: `src/verticals/warehouse/features.py` |
| **3.2** Build logistics cost model | Total cost = facility + inbound + outbound + labour + inventory | New: `src/verticals/warehouse/economics.py` |
| **3.3** Implement facility location-allocation optimizer | Min-cost FLP with $y_i$, $x_{ij}$ variables, capacity + coverage constraints | New: `src/verticals/warehouse/optimizer.py` |
| **3.4** Warehouse sub-type selector | Regional DC / Last-mile / Cold storage → different feature weights | Modified: `ControlsCard.tsx` |
| **3.5** Coverage visualization | Demand allocation polygons, service level heatmap | Modified: `CityMap.tsx` |
| **3.6** Warehouse-specific CellDetail | Total cost breakdown (pie chart), coverage %, cost per delivery | Modified: `CellDetail.tsx` |

### Milestone 4: Data Validation & Expansion
> Establish credibility, then scale.

| Task | What Changes |
|------|-------------|
| **4.1** Document data quality per city | Feature coverage matrix, provenance audit | New: `DATA_QUALITY.md` |
| **4.2** Custom city via bbox | User draws bounding box or enters coordinates | New: `frontend/src/components/dashboard/CustomCityModal.tsx` |
| **4.3** Add 5-10 more validated cities | Only cities with real OSM + population + routing data | Modified: `src/city_grids.py` |
| **4.4** Comparison mode | Side-by-side cell comparison (2-3 locations) | New: `frontend/src/components/dashboard/ComparePanel.tsx` |
| **4.5** Report export (PDF/Excel) | Location summary with map, economics, SHAP, risk | New: `api/report.py` |

---

## What We Explicitly Defer

| Feature | Why Defer |
|---------|-----------|
| Multi-city portfolio optimizer | Needs validated single-city first |
| JWT auth / multi-tenancy | Not needed until commercial |
| What-if simulator | Nice-to-have after core works |
| Historical validation dashboard | Needs real outcome data |
| Thompson Sampling as production feature | Needs real feedback loop; keep as experimental module |
| 50-city expansion | 3-5 validated cities > 50 synthetic ones |

---

## Summary of Key Corrections from Review

| Issue | Before | After |
|-------|--------|-------|
| **Data honesty** | Features mixed real + synthetic without labeling | Every feature tagged with provenance; confidence badge in UI |
| **Break-even formula** | `CAPEX / monthly_profit` | `Fixed Costs / Contribution Margin Ratio`; payback = `Investment / Monthly Cash Flow` (N/A if negative) |
| **Contribution per order** | `AOV × margin - rider - commission` (potential double-count) | Each cost listed separately: food, packaging, platform, delivery, other variable |
| **Warehouse coverage** | Sum of coverage %s (double-counts customers) | Demand allocation: each cell assigned to exactly one warehouse ($\sum_i x_{ij} = 1$) |
| **Warehouse separation** | Forced min_separation_km | Removed by default; coverage + economics prevent redundancy naturally |
| **ML vs Economics** | Model asked to predict financials | ML predicts demand/probability; economics engine converts to financials using user assumptions |
| **Thompson Sampling** | Used as production cold-start | Retained as experimental; clearly labeled; only useful with real feedback |
| **City coverage** | 50 cities with synthetic data | 3-5 cities with documented real data quality first |
| **Timeline** | 22 fixed days | Milestone-based; no false day estimates |

> [!TIP]
> **The core principle**: The sophistication of the software and the reliability of its business predictions are two separate achievements. This plan aims to demonstrate **both** — clean architecture AND honest, defensible predictions.
