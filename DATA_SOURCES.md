# Jal Drishti — Data Sources & Integrity Catalogue

> **Complete Transparency Matrix on Data Provenance, Public APIs, and Calibrated Prototypes**

---

## 1. Master Data Catalogue

| Dataset Layer | Primary Data Source | Fields / Schema | Geographic Coverage | Provenance Status | Fallback / Missing Data Behavior |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Meteorology / Precipitation** | Open-Meteo REST API (`api.open-meteo.com`) | `precipitation`, `rain`, `temperature_2m`, `relative_humidity_2m`, `precipitation_probability`, `wind_speed_10m` | Configurable Pilot Area Coordinates (GK-1 & North Delhi) | **REAL / LIVE API** | Automatically switches to calibrated demo weather with explicit `SYNTHETIC` badge and error logging. |
| **Main Drainage Network** | User Provided Dataset (Delhi Drainage Master Plan / I&FC Dept) | `drain_id`, `name`, `type`, `latitude`, `longitude`, `width_m`, `depth_m`, `length_m`, `capacity_cusec`, `siltation_%`, `outfall` | 15 Major Outfall Drains across North Delhi Basin (Bhalswa, Burari, Jahangirpuri, Rohini, Alipur, Mungeshpur, etc.) | **REAL** | Seeded directly into SQLite database with `data_status='REAL'`. |
| **Road Drain Cross-Sections** | User Provided Dataset (Alipur Block PWD Drainage Records) | 25 Sections: `Badli-Bawana Road`, `Yamuna Canal to Badli Chowk`, `Box Drain`, `Rectangular Drain`, `width` ($0.33\text{m} - 1.12\text{m}$), `length` ($19\text{m} - 2773\text{m}$), `material` (Concrete) | Badli / Alipur / Rohini Corridor | **REAL** | Seeded directly into SQLite database with `data_status='REAL'`. |
| **Urban Pilot Catchments** | Delhi Municipal Ward Boundaries / OpenStreetMap | `name`, `city`, `boundary_geojson` (Polygon), `center_lat`, `center_lon`, `zoom`, `is_active` | Pilot 1: Greater Kailash-1, South Delhi<br>Pilot 2: North Delhi Basin (Rohini-Badli-Burari) | **REAL / CONFIGURABLE** | Multiple pilot areas can be registered and activated via Admin or UI dropdown. |
| **Topography / Elevation / Slope** | Copernicus DEM GLO-30 (European Space Agency Data Space) | `elevation_m` (AMSL), `slope_deg`, `slope_pct`, `is_low_lying_depression` | Pilot Area Bounding Boxes ($30\text{m} \times 30\text{m}$ resolution) | **DERIVED / REAL UPLOAD** | GeoTIFF adapter available; uses calibrated topographic model of Delhi ridge vs alluvial plain if GeoTIFF is not present. |
| **Hydraulic Flow Parameters** | Rational Runoff ($Q = CIA/360$) & Manning's Flow Formulation | $Q_{in}$ (m³/s), $Q_{cap}$ (m³/s), $Q_{eff}$ (m³/s), standing water volume ($V$), inundation depth ($\text{cm}$) | All monitored road segments | **DERIVED** | Computed deterministically by Python `HydraulicEngine` across 0–3h horizon. |
| **Historical Hotspots** | Delhi Traffic Police Waterlogging Advisories & MCD Records | `event_id`, `location`, `latitude`, `longitude`, `observed_depth_cm`, `severity`, `historical_flood_frequency` | Major recurring flood nodes (Savitri Underpass, Archana Junction, Yamuna Canal Badli Chowk, Bhalswa Low Point) | **REAL / HISTORICAL** | Real official hotspot coordinates and severity tags. Missing depth values kept null. |
| **Citizen Incident Reports** | Jal Drishti In-App Crowd Reporter with Browser Geolocation | `description`, `category`, `severity`, `latitude`, `longitude`, `timestamp`, `nlp_tags`, `flood_related`, `confidence` | Live user coordinates snapped to nearest road segment within 500m | **REAL / CROWDSOURCED** | Browser GPS coordinates ingested directly without manual entry; NLP classifies severity and weights road risk confidence. |
| **ML Flood Risk Classifier** | Random Forest (100 Decision Trees) | 12 features: Rain intensity, 3h cumulative rain, drain capacity, rain prob, catchment, slope, runoff coeff, siltation, elevation, history, citizen reports, pumps | Multi-class: `SAFE`, `LOW`, `MODERATE`, `HIGH` | **CALIBRATED PROTOTYPE** | Model trained on physics-consistent synthetic data for prototype evaluation; ready for historical event dataset replacement. |
| **IMD Radar / SCADA Pump Telemetry** | India Meteorological Department & Municipal SCADA | Real-time radar reflectivity & live pump station discharge sensors | National Capital Region | **FUTURE / INTEGRATION INTERFACE** | Clean adapter interfaces implemented; requires official municipal department credentials. |

---

## 2. Real vs Derived vs Synthetic Clarification

1. **REAL**:
   - Live Open-Meteo precipitation forecasts for the exact pilot area coordinates.
   - User-provided 15 major drains and 25 road & drain cross-sections.
   - Real-time citizen GPS submissions.
   - Real historical flood advisory hotspot locations.

2. **DERIVED**:
   - Terrain slopes derived from digital elevation data.
   - Inflow runoff $Q_{in}$ computed using the Rational Method.
   - Effective drain discharge $Q_{eff}$ computed using Manning's equation and siltation percentages.
   - 0–3h flood depths computed by mass balance differential volume accumulation.
   - Safe detour routing computed by graph hazard penalty avoidance.

3. **SYNTHETIC / CALIBRATED**:
   - The ML training dataset generated under physical hydrological bounds to demonstrate model training and feature explainability.
   - Offline fallback weather when external internet access is unavailable.

4. **FUTURE**:
   - Official IMD GeoServer WFS access & municipal automated pump telemetry (requires departmental credentials).
