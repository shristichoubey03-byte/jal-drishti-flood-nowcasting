import math
from typing import Dict, List, Any, Optional

class HydraulicEngine:
    """
    Applied Urban Stormwater Hydraulic Engine.
    Implements:
      1. Rational Runoff Method: Q_in = (C * I * A) / 360  [m³/s]
      2. Manning's Open/Closed Channel Flow: Q_cap = (1/n) * A * Rh^(2/3) * S^(1/2)  [m³/s]
      3. Blockage & Pump Discharge Correction: Q_eff = Q_cap * (1 - blockage/100) + Q_pump
      4. Dynamic Inundation Depth Simulation across [0, 30, 60, 120, 180] minute intervals.
    """

    DEFAULT_THRESHOLDS = {
        'SAFE_MAX': 10.0,      # <10 cm
        'LOW_MAX': 25.0,       # 10-25 cm
        'MODERATE_MAX': 50.0,  # 25-50 cm
        'HIGH_MIN': 50.0       # >=50 cm
    }

    @staticmethod
    def calculate_rational_runoff(c: float, intensity_mm_hr: float, catchment_area_ha: float) -> float:
        """
        Rational Runoff Equation:
        Q_in = (C * I * A) / 360
        where:
          C = Runoff coefficient (dimensionless, 0.70-0.95 for urban concrete/asphalt)
          I = Rainfall intensity (mm/hr)
          A = Catchment area (Hectares)
        Returns:
          Runoff flow rate Q_in in cubic meters per second (m³/s).
        """
        if intensity_mm_hr <= 0 or catchment_area_ha <= 0:
            return 0.0
        c_clamped = max(0.1, min(1.0, c))
        return (c_clamped * intensity_mm_hr * catchment_area_ha) / 360.0

    @staticmethod
    def calculate_manning_capacity(
        width_m: float,
        depth_m: float,
        manning_n: float = 0.015,
        slope: float = 0.001
    ) -> float:
        """
        Manning's Uniform Flow Equation:
        Q_cap = (1 / n) * A * (Rh ** (2/3)) * (S ** (1/2))
        where:
          n = Manning's roughness coefficient (0.013-0.018 for smooth concrete)
          A = Cross-sectional flow area (w * d) in m²
          Rh = Hydraulic radius = A / P_wetted in meters
          S = Hydraulic / bed slope (m/m)
        Returns:
          Discharge capacity Q_cap in m³/s.
        """
        w = max(0.2, width_m)
        d = max(0.2, depth_m)
        n = max(0.010, manning_n)
        s = max(0.0002, slope)

        # Rectangular / Box cross-section
        area = w * d
        wetted_perimeter = w + 2.0 * d
        rh = area / wetted_perimeter

        q_cap = (1.0 / n) * area * (rh ** (2.0 / 3.0)) * (s ** 0.5)
        return max(0.01, q_cap)

    @classmethod
    def calculate_effective_drainage(
        cls,
        q_cap: float,
        blockage_pct: float = 0.0,
        pump_capacity_lps: float = 0.0
    ) -> float:
        """
        Computes effective outflow capacity accounting for siltation/debris and pumps:
        Q_eff = Q_cap * (1 - blockage/100) + (pump_capacity_lps / 1000)
        """
        blockage = max(0.0, min(95.0, blockage_pct))
        q_drain_effective = q_cap * (1.0 - (blockage / 100.0))
        q_pump_m3s = max(0.0, pump_capacity_lps) / 1000.0
        return q_drain_effective + q_pump_m3s

    @classmethod
    def determine_risk_level(cls, depth_cm: float) -> str:
        """Categorize water depth into prototype risk levels."""
        if depth_cm < cls.DEFAULT_THRESHOLDS['SAFE_MAX']:
            return 'SAFE'
        elif depth_cm < cls.DEFAULT_THRESHOLDS['LOW_MAX']:
            return 'LOW'
        elif depth_cm < cls.DEFAULT_THRESHOLDS['MODERATE_MAX']:
            return 'MODERATE'
        else:
            return 'HIGH'

    @classmethod
    def simulate_road_forecast(
        cls,
        road_params: Dict[str, Any],
        rainfall_series: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Simulate 0-3 hour flood depths across discrete steps:
        [Now (0m), +30m, +1h, +2h, +3h]

        road_params expects:
          - runoff_coefficient (float)
          - catchment_area_ha (float)
          - road_surface_area_sqm (float)
          - drain_width (float)
          - drain_depth (float)
          - manning_n (float)
          - slope (float)
          - blockage_percentage (float)
          - pump_capacity_lps (float)
          - elevation (float)

        rainfall_series is a list of 5 items with keys:
          - time_label: 'now', '30m', '1h', '2h', '3h'
          - minutes_offset: 0, 30, 60, 120, 180
          - rainfall_mm_hr: float
        """
        c = road_params.get('runoff_coefficient', 0.85)
        catchment_ha = road_params.get('catchment_area_ha', 2.0)
        surface_area = max(500.0, road_params.get('road_surface_area_sqm', 4000.0))
        
        d_width = road_params.get('drain_width', 1.12)
        d_depth = road_params.get('drain_depth', 1.20)
        m_n = road_params.get('manning_n', 0.015)
        d_slope = max(0.0005, road_params.get('slope', 0.5) / 100.0)
        blockage = road_params.get('blockage_percentage', 15.0)
        pump_lps = road_params.get('pump_capacity_lps', 0.0)

        # Baseline drain capacity
        q_cap = cls.calculate_manning_capacity(d_width, d_depth, m_n, d_slope)
        q_eff = cls.calculate_effective_drainage(q_cap, blockage, pump_lps)

        forecast_results = {}
        current_standing_volume_m3 = 0.0
        previous_minutes = 0

        for step in rainfall_series:
            label = step.get('time_label', 'now')
            minutes = step.get('minutes_offset', 0)
            intensity = step.get('rainfall_mm_hr', 0.0)
            
            # Time delta in seconds
            dt_seconds = (minutes - previous_minutes) * 60 if minutes > previous_minutes else 1800 # 30 min default
            if dt_seconds <= 0:
                dt_seconds = 1800

            # Runoff generated
            q_in = cls.calculate_rational_runoff(c, intensity, catchment_ha)
            
            # Net accumulation rate
            net_rate = q_in - q_eff

            if net_rate > 0:
                # Inflow exceeds outflow: water accumulates
                added_volume = net_rate * dt_seconds
                current_standing_volume_m3 += added_volume
            else:
                # Outflow exceeds inflow: water drains
                drained_volume = abs(net_rate) * dt_seconds
                current_standing_volume_m3 = max(0.0, current_standing_volume_m3 - drained_volume)

            # Inundation depth calculation (volume / surface area -> convert to cm)
            # Factor in mild depression storage (1 cm threshold before noticeable pooling)
            raw_depth_m = current_standing_volume_m3 / surface_area
            depth_cm = round(raw_depth_m * 100.0, 1)

            # If it's heavily raining right now, there is also direct sheet-flow ponding
            if intensity > 15.0 and depth_cm < 4.0:
                depth_cm = round(depth_cm + (intensity / 10.0), 1)

            risk = cls.determine_risk_level(depth_cm)

            forecast_results[label] = {
                'time_label': label,
                'minutes_offset': minutes,
                'rainfall_mm_hr': round(intensity, 1),
                'q_inflow_m3s': round(q_in, 3),
                'q_capacity_m3s': round(q_cap, 3),
                'q_effective_m3s': round(q_eff, 3),
                'predicted_depth_cm': depth_cm,
                'risk_level': risk,
                'drain_utilization_pct': min(100.0, round((q_in / max(0.001, q_eff)) * 100.0, 1))
            }
            previous_minutes = minutes

        return forecast_results
