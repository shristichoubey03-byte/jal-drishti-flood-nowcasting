# Smart India Hackathon (SIH) 2026

### Jal Drishti (जल दृष्टि) — Urban Flood Nowcasting & Safe Route System

> **A realistic, demonstrable, and explainable decision-support prototype for municipal authorities, disaster response teams, and citizens.**

---

## 1. Project Overview

**Jal Drishti** is an integrated Urban Flood Nowcasting (0–3 hour horizon: **Now, +30m, +1h, +2h, +3h**) and Safe Route Navigation System designed for high-density metropolitan areas like Delhi NCR. 

It synthesizes:
1. **Live Open-Meteo Weather Forecasts** (Hourly precipitation, rain intensity, temperature, humidity).
2. **Delhi Drainage Master Plan & PWD Cross-Sections** (15 major outfall drains & 25 road drain cross-sections with exact dimensions).
3. **Copernicus DEM GLO-30 Topographic Data** (30m elevation & terrain slope gradients).
4. **Hydraulic Physics Engine** (Rational Runoff $Q = CIA/360$ & Manning's Open/Closed Channel Flow).
5. **Applied Random Forest ML Flood Risk Classifier** (100 trees, multi-class risk probability & feature importance).
6. **Crowd-sourced Citizen Text Reports with Browser GPS Auto-Ingestion & NLP Severity Tagging**.
7. **Flood-Aware Safe Route Engine** (Identifies submerged segments and computes safe detour paths).
8. **Interactive Leaflet GIS Dashboard** with real-time 0–3h time scrubber, road diagnostics, and AI explainability.

---

## 2. System Architecture

```
                      ┌──────────────────────────────────────────────┐
                      │            EXTERNAL DATA SOURCES             │
                      │  • Open-Meteo API (Live Hourly Rain)         │
                      │  • Copernicus DEM GLO-30 (Raster / Slope)    │
                      │  • Delhi Master Plan Drainage Data           │
                      └──────────────────────┬───────────────────────┘
                                             │
                                             ▼
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                              DJANGO REST FRAMEWORK BACKEND                              │
│                                                                                         │
│  ┌───────────────────────┐   ┌──────────────────────┐   ┌──────────────────────────┐    │
│  │    Weather Service    │   │      DEM Service     │   │     Drainage Service     │    │
│  │ (Open-Meteo + Cache)  │   │  (Elevation & Slope) │   │  (Capacities & Blockage) │    │
│  └───────────┬───────────┘   └──────────┬───────────┘   └────────────┬─────────────┘    │
│              │                          │                            │                  │
│              └──────────────────┬───────┴────────────────────────────┘                  │
│                                 ▼                                                       │
│             ┌─────────────────────────────────────────┐                                 │
│             │     Hydraulic Physics Engine            │                                 │
│             │  • Rational Runoff: Q_in = C*I*A/360    │                                 │
│             │  • Manning Eq: Q_cap = (1/n)*A*R^(2/3)  │                                 │
│             │  • Net Accumulation & Water Depth (cm)  │                                 │
│             └───────────────────┬─────────────────────┘                                 │
│                                 │                                                       │
│                                 ▼                                                       │
│             ┌─────────────────────────────────────────┐                                 │
│             │      Machine Learning Risk Engine       │                                 │
│             │  • Random Forest Classifier             │                                 │
│             │  • Features: Rain, Slope, Cap, Silt, Hz │                                 │
│             │  • Predicts: SAFE, LOW, MOD, HIGH       │                                 │
│             │  • Explainability Diagnostics           │                                 │
│             └───────────────────┬─────────────────────┘                                 │
│                                 │                                                       │
│                                 ▼                                                       │
│             ┌─────────────────────────────────────────┐   ┌──────────────────────────┐  │
│             │      Safe Route & Risk Evaluator        │   │ Citizen Report Service   │  │
│             │  • Route segment intersection           │   │ • GPS auto-snapping      │  │
│             │  • Water depth & danger scoring         │   │ • Keyword NLP extraction │  │
│             │  • Safer detour calculation             │   │ • Confidence weighting   │  │
│             └───────────────────┬─────────────────────┘   └────────────┬─────────────┘  │
│                                 │                                      │                │
└─────────────────────────────────┼──────────────────────────────────────┼────────────────┘
                                  ▼                                      ▼
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                               REACT GIS DASHBOARD                                       │
│  • Interactive Leaflet Map (Roads, Drains, Hotspots, Reports, Risk Isochrones)          │
│  • 0–3 Hour Forecast Scrubber (NOW, +30m, +1h, +2h, +3h) with dynamic color transitions │
│  • Road Detail Drawer with Physical Hydraulic Breakdown & AI Explainability             │
│  • Citizen Reporting Widget with Automatic Geolocation API                              │
│  • Safe Route Planner with Hazard Bypass Recommendation                                 │
│  • Data Source Status Matrix (REAL / DERIVED / SYNTHETIC)                               │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Mathematical & Hydraulic Engine

### A. Rational Runoff Method
Estimates peak stormwater runoff rate $Q_{in}$ entering the road drainage catchment:
$$Q_{in} = \frac{C \cdot I \cdot A}{360} \quad [\text{m}^3/\text{s}]$$
- $C$: Runoff coefficient ($0.85 - 0.88$ for paved urban corridors).
- $I$: Rainfall intensity from Open-Meteo ($\text{mm}/\text{hr}$).
- $A$: Catchment area in Hectares ($\text{ha}$).

### B. Manning's Open / Closed Channel Flow Equation
Estimates theoretical drain conveyance capacity $Q_{cap}$:
$$Q_{cap} = \frac{1}{n} \cdot A_{drain} \cdot R_h^{2/3} \cdot S^{1/2} \quad [\text{m}^3/\text{s}]$$
- $n$: Manning's roughness coefficient ($0.013 - 0.016$ for smooth concrete).
- $A_{drain} = \text{width} \times \text{depth}$ ($\text{m}^2$).
- $R_h = \frac{A_{drain}}{P_{wetted}}$ (Hydraulic radius).
- $S$: Bed slope / hydraulic gradient ($\text{m}/\text{m}$).

### C. Effective Discharge & Water Inundation Simulation
Accounts for siltation/debris blockage and installed dewatering pumps:
$$Q_{eff} = Q_{cap} \times \left(1 - \frac{\text{blockage}\%}{100}\right) + \frac{Q_{pump}}{1000}$$
$$\Delta Q = \max(0.0, Q_{in} - Q_{eff})$$
$$\Delta V = \Delta Q \times \Delta t \quad [\text{m}^3]$$
$$\text{Water Depth (cm)} = \frac{\Delta V}{A_{road}} \times 100$$

### D. Prototype Risk Thresholds
- **SAFE**: Depth $< 10\text{ cm}$
- **LOW**: Depth $10 - 25\text{ cm}$
- **MODERATE**: Depth $25 - 50\text{ cm}$
- **HIGH**: Depth $\ge 50\text{ cm}$

---

## 4. Applied Machine Learning Model

- **Algorithm**: Random Forest Classifier (100 estimators, max depth 10).
- **Features Used**:
  1. `rainfall_intensity` ($\text{mm}/\text{h}$)
  2. `cumulative_rainfall_3h` ($\text{mm}$)
  3. `drain_capacity_m3s` ($\text{m}^3/\text{s}$)
  4. `rainfall_probability` ($\%$)
  5. `catchment_area_ha` ($\text{ha}$)
  6. `slope` ($\%$)
  7. `runoff_coefficient` ($C$)
  8. `blockage_pct` ($\%$)
  9. `elevation` ($\text{m}$)
  10. `historical_flood_frequency`
  11. `citizen_report_count`
  12. `pump_capacity_lps`
- **Explainability**: Every road segment endpoint (`/api/roads/<id>/explanation/`) returns human-readable diagnostic drivers and multi-class probability scores.
- **Disclaimer**: *"Prototype ML model — performance depends on availability and quality of labelled historical flood data."*

---

## 5. Quick Start & Installation

### Prerequisites
- Python 3.10+ (tested on Python 3.14)
- Modern web browser (Chrome, Edge, Firefox)

### Step 1: Install Dependencies
```bash
pip install -r requirements.txt
```

### Step 2: Apply Migrations
```bash
cd backend
python manage.py makemigrations nowcasting
python manage.py migrate
```

### Step 3: Seed Datasets
Populates the 15 provided drains, 25 road & drain cross-sections, Greater Kailash-1, North Delhi basin, and historical hotspots:
```bash
python manage.py seed_demo_data
```

### Step 4: Train ML Model
Trains the Random Forest flood hazard classifier and saves `risk_model.joblib`:
```bash
python manage.py train_risk_model
```

### Step 5: Start Server
```bash
python manage.py runserver 127.0.0.1:8000
```
Open **[http://127.0.0.1:8000/](http://127.0.0.1:8000/)** in your browser.

---

## 6. Key REST API Endpoints

| Endpoint | Method | Description |
| :--- | :--- | :--- |
| `/api/pilot-areas/` | `GET` | Lists all configured pilot areas |
| `/api/pilot-areas/<id>/activate/` | `POST` | Switches the active pilot area |
| `/api/roads/` | `GET` | Lists road segments with 0-3h nowcast depths |
| `/api/roads/<id>/forecast/` | `GET` | Returns 0-3h timeline for specific road |
| `/api/roads/<id>/explanation/` | `GET` | Returns AI diagnostic & hydraulic drivers |
| `/api/roads/refresh_predictions/` | `POST` | Recomputes predictions for active area |
| `/api/drainage/` | `GET` | Lists drainage network channels and capacities |
| `/api/historical-events/` | `GET` | Historical waterlogging hotspot records |
| `/api/citizen-reports/` | `GET, POST`| Submit / list crowd-sourced GPS reports |
| `/api/weather/current/` | `GET` | Live Open-Meteo observation |
| `/api/weather/forecast/` | `GET` | 0-3 hour precipitation forecast |
| `/api/risk/summary/` | `GET` | High-level risk metrics for top dashboard cards |
| `/api/routes/calculate/` | `POST` | Flood hazard safe route calculation |
| `/api/telemetry/summary/` | `GET` | System health & engine telemetry status |

---

## 7. Data Provenance & Realism
The system strictly enforces data transparency:
- **REAL**: Live Open-Meteo weather, User-provided 15 major drains and 25 road/drain cross-sections, Citizen GPS reports.
- **DERIVED**: Copernicus DEM 30m slopes, Rational Method runoff rates, Manning discharge capacities, safe detour routing.
- **SYNTHETIC / CALIBRATED**: ML training dataset, fallback weather for offline testing.
- **FUTURE / UNAVAILABLE**: Direct telemetry from IMD radar & municipal SCADA pump sensors (interfaces ready).
