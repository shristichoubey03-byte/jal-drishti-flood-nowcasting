# Jal Drishti (जल दृष्टि) — SIH Evaluation & Technical Defense Guide

---

## 1. Problem Statement
Every monsoon season, Indian metropolitan cities (like Delhi NCR, Mumbai, Bengaluru) suffer severe urban waterlogging, paralyzing traffic, stalling vehicles in underpasses, causing economic losses in crores, and threatening human lives.

**Current Limitations of Existing Approaches:**
1. **Macro-scale weather forecasts (City-wide)**: Knowing "Delhi will receive 30mm rain" does not tell a commuter whether *Savitri Underpass* or *Badli Chowk* is passable.
2. **Delayed Response**: Municipalities act *after* water has already accumulated.
3. **Black-box Predictions**: Pure ML models lack physical grounding and fail on edge weather scenarios.
4. **Lack of Commuter Guidance**: Standard navigation apps do not factor in real-time or nowcasted flood depths.

---

## 2. The Jal Drishti Solution
**Jal Drishti** bridges the gap between meteorological forecasting, urban civil engineering, and citizen navigation by building an **Explainable Physics-Informed Urban Flood Nowcasting System (0–3 Hour Horizon)**.

### Core Pillars of Innovation:
1. **Hybrid Architecture (Physics + ML)**:
   - Uses **Rational Runoff Method** ($Q = CIA/360$) and **Manning's Equation** to compute physical stormwater balance.
   - Uses **Random Forest ML Classifier** to model nonlinear vulnerability, historical frequency, and crowd signals.
2. **Hyperlocal Nowcasting**:
   - Provides predicted water depths at $+0\text{m}$, $+30\text{m}$, $+1\text{h}$, $+2\text{h}$, and $+3\text{h}$ for individual road segments.
3. **AI Explainability ("Why is this road high risk?")**:
   - Decomposes predictions into human-readable engineering drivers (e.g. "Low elevation $208\text{m}$, $35\%$ drain siltation, and $45\text{mm}/\text{h}$ rainfall exceeding effective discharge by $0.28\text{ m}^3/\text{s}$").
4. **Crowdsourced GPS Reporting with Rule-Based NLP**:
   - Citizens report waterlogging with one-click GPS auto-location.
   - Text is analyzed for severity keywords and used as weighted evidence without distorting ground truth.
5. **Flood-Aware Safe Route Navigation**:
   - Compares direct shortest routes against flood hazard levels and recommends safe detour alternatives avoiding submerged corridors.
6. **Complete Data Realism & Transparency**:
   - Strict labelling of **REAL**, **DERIVED**, and **SYNTHETIC** components.

---

## 3. Likely Judge Questions & How to Defend

### Q1: "Why not use Deep Learning / pure ML alone for flood prediction?"
**Defense:**
> *"Urban flood dynamics are governed by physical conservation of mass. Pure ML without hydraulic constraints can hallucinate impossible water depths or fail on unprecedented rainfall intensities. In Jal Drishti, we use a hybrid approach: the Rational Method and Manning's Equation calculate the core fluid mass balance, while the Random Forest classifier learns empirical siltation, historical frequency, and topographic vulnerability patterns. This ensures both physical realism and machine learning adaptability."*

---

### Q2: "How do you prevent fake or spam citizen reports from corrupting the risk model?"
**Defense:**
> *"Citizen reports are treated as supporting evidence rather than absolute ground truth. When a citizen submits a report:
> 1. The backend performs keyword NLP to verify flood relevance.
> 2. The report is spatially snapped to the nearest road segment.
> 3. An isolated single report cannot override hydraulic calculations. Multiple reports in the same road corridor over the last 3 hours increase the confidence score and apply a bounded evidence adjustment."*

---

### Q3: "What happens if Open-Meteo or external APIs go offline during a storm?"
**Defense:**
> *"Jal Drishti features a resilient caching and graceful degradation layer:
> 1. Forecast data is cached in memory and database with a 10-minute TTL.
> 2. If the external API fails or network connectivity drops, the system seamlessly serves the latest cached observation or triggers a calibrated fallback mode.
> 3. The UI immediately flags this with a clear `FALLBACK / LAST KNOWN` indicator to maintain operational awareness."*

---

### Q4: "How is the safe route calculated?"
**Defense:**
> *"The routing engine evaluates the road segments between the origin and destination at the selected nowcast horizon (e.g. Now vs +1 Hour). If any segment exceeds the danger threshold ($25\text{ cm}$), that segment is assigned a high penalty in the routing graph, and a bypass detour is computed that routes traffic through elevated, well-drained road segments."*

---

### Q5: "What are the limitations of this prototype?"
**Defense:**
> *"As an academic prototype for SIH evaluation:
> 1. The pilot covers configured urban catchments (Greater Kailash-1 and North Delhi Basin).
> 2. Drainage cross-sections use available Delhi Master Plan and PWD records; full municipal deployment would integrate real-time SCADA flow sensors in pump stations and radar WFS feeds from IMD.
> 3. The ML model is trained on a calibrated physical distribution, designed as a drop-in architecture ready to receive historical municipal flood logs."*

---

## 4. Key Demonstration Checklist for Evaluation
- [x] Show the active pilot area (Greater Kailash-1) with live Open-Meteo weather badge.
- [x] Step through the **0–3h Nowcast Timeline** (NOW $\rightarrow$ +30m $\rightarrow$ +1h $\rightarrow$ +2h $\rightarrow$ +3h) and watch the map road colors dynamically shift from Green (Safe) to Orange/Red (Hazard).
- [x] Click a road segment to open the **Road Diagnostic Drawer** and explain the **Hydraulic Balance** ($Q_{in}$ vs $Q_{eff}$) and **Explainable AI Breakdown**.
- [x] Switch to the **North Delhi Drainage Basin** pilot area to demonstrate multi-area support utilizing the 15 provided drains and 25 road cross-sections.
- [x] Open the **Safe Route Navigator**, enter Origin & Destination, and show the flooded road warning along with the recommended bypass route.
- [x] Submit a **Citizen Flood Report** with one-click GPS detection and verify its immediate appearance on the GIS map.
- [x] Open the **Data Transparency Matrix** to show the judges our strict demarcation of REAL, DERIVED, and SYNTHETIC data.
