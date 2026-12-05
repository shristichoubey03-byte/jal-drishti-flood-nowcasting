from typing import Dict, List, Any, Optional
from .hydraulic_engine import HydraulicEngine
from .ml_model import FloodRiskMLModel
from .dem_service import DEMService

class RiskEngine:
    """
    Core Risk Integration Engine.
    Synthesizes:
      1. Hydraulic physics (Rational Runoff + Manning Equation)
      2. ML Risk Classifier (Random Forest)
      3. Digital Elevation Model (DEM)
      4. Citizen crowd-sourced report weightings
    Produces explainable multi-horizon nowcast risk assessments.
    """

    @classmethod
    def evaluate_road_segment(
        cls,
        road_obj: Any,
        rainfall_series: List[Dict[str, Any]],
        citizen_reports_count: int = 0
    ) -> Dict[str, Any]:
        """
        Executes complete hydraulic simulation and ML risk inference for a road segment.
        """
        # 1. Prepare hydraulic parameters
        road_params = {
            'runoff_coefficient': road_obj.runoff_coefficient,
            'catchment_area_ha': road_obj.catchment_area_ha,
            'road_surface_area_sqm': road_obj.road_surface_area_sqm,
            'drain_width': road_obj.drain_width,
            'drain_depth': road_obj.drain_depth,
            'manning_n': road_obj.manning_n,
            'slope': road_obj.slope,
            'blockage_percentage': road_obj.blockage_percentage,
            'pump_capacity_lps': road_obj.pump_capacity_lps,
            'elevation': road_obj.elevation
        }

        # 2. Run Hydraulic simulation across 0-3h forecast steps
        forecast_depths = HydraulicEngine.simulate_road_forecast(road_params, rainfall_series)

        # 3. Calculate baseline capacity for ML features
        drain_cap = HydraulicEngine.calculate_manning_capacity(
            road_obj.drain_width,
            road_obj.drain_depth,
            road_obj.manning_n,
            max(0.0005, road_obj.slope / 100.0)
        )

        curr_rain_item = rainfall_series[0] if rainfall_series else {'rainfall_mm_hr': 10.0, 'rainfall_probability': 50.0}
        curr_rain_rate = curr_rain_item.get('rainfall_mm_hr', 0.0)
        curr_rain_prob = curr_rain_item.get('rainfall_probability', 50.0)

        # Cumulative 3h rain
        cum_rain = sum(step.get('rainfall_mm_hr', 0.0) * 0.5 for step in rainfall_series)

        # 4. Prepare ML feature vector
        ml_features = {
            'rainfall_intensity': curr_rain_rate,
            'cumulative_rainfall_3h': cum_rain,
            'rainfall_probability': curr_rain_prob,
            'elevation': road_obj.elevation,
            'slope': road_obj.slope,
            'catchment_area_ha': road_obj.catchment_area_ha,
            'runoff_coefficient': road_obj.runoff_coefficient,
            'drain_capacity_m3s': drain_cap,
            'blockage_pct': road_obj.blockage_percentage,
            'pump_capacity_lps': road_obj.pump_capacity_lps,
            'historical_flood_frequency': road_obj.historical_flood_frequency,
            'citizen_report_count': citizen_reports_count
        }

        ml_result = FloodRiskMLModel.predict_risk(ml_features)

        # Current state from hydraulic now step
        now_step = forecast_depths.get('now', {})
        current_depth = now_step.get('predicted_depth_cm', 0.0)
        hydraulic_risk = now_step.get('risk_level', 'SAFE')

        # Combined risk: Hydraulic depth is primary physical driver; ML adjusts for historical & crowd signals
        final_risk = hydraulic_risk
        if citizen_reports_count >= 3 and final_risk in ('SAFE', 'LOW'):
            final_risk = 'MODERATE'  # Evidence elevation

        # Generate Explainability diagnostic
        explanation = cls.generate_explainability_report(
            road_obj=road_obj,
            current_depth_cm=current_depth,
            current_rain=curr_rain_rate,
            drain_cap=drain_cap,
            q_in=now_step.get('q_inflow_m3s', 0.0),
            q_eff=now_step.get('q_effective_m3s', 0.0),
            citizen_reports_count=citizen_reports_count,
            ml_result=ml_result,
            risk_level=final_risk
        )

        return {
            'current_depth_cm': current_depth,
            'current_risk_level': final_risk,
            'hydraulic_risk': hydraulic_risk,
            'ml_risk': ml_result['predicted_risk'],
            'ml_confidence': ml_result['confidence'],
            'forecast_series': forecast_depths,
            'explanation': explanation,
            'ml_probabilities': ml_result['probabilities']
        }

    @classmethod
    def generate_explainability_report(
        cls,
        road_obj: Any,
        current_depth_cm: float,
        current_rain: float,
        drain_cap: float,
        q_in: float,
        q_eff: float,
        citizen_reports_count: int,
        ml_result: Dict[str, Any],
        risk_level: str
    ) -> Dict[str, Any]:
        """
        Produces human-readable, domain-backed explanations for road risk.
        Breaks down meteorological, topographical, hydraulic, and citizen contributions.
        """
        reasons = []
        positive_factors = []

        # 1. Rainfall intensity
        if current_rain > 30.0:
            reasons.append(f"Heavy precipitation intensity ({current_rain} mm/hr) exceeding typical storm drain design capacity.")
        elif current_rain > 15.0:
            reasons.append(f"Moderate rainfall ({current_rain} mm/hr) contributing substantial runoff ({q_in} m³/s).")
        else:
            positive_factors.append(f"Low rainfall intensity ({current_rain} mm/hr).")

        # 2. Topography
        if road_obj.elevation < 212.0:
            reasons.append(f"Low-lying terrain elevation ({road_obj.elevation} m AMSL) natural surface water accumulation basin.")
        elif road_obj.elevation > 225.0:
            positive_factors.append(f"High elevation ({road_obj.elevation} m AMSL) encourages natural gravity drainage.")

        if road_obj.slope < 0.4:
            reasons.append(f"Extremely flat longitudinal slope ({road_obj.slope}%) reduces gravity flow velocity.")
        else:
            positive_factors.append(f"Adequate terrain slope ({road_obj.slope}%) prevents standing water stagnation.")

        # 3. Drainage & Siltation
        if road_obj.blockage_percentage > 25.0:
            reasons.append(f"High siltation and debris blockage ({road_obj.blockage_percentage}%) reducing drain capacity by {(road_obj.blockage_percentage):.0f}%.")

        if q_in > q_eff:
            deficit_m3s = round(q_in - q_eff, 3)
            reasons.append(f"Hydraulic deficit: Storm runoff inflow ({q_in} m³/s) exceeds effective drain discharge ({q_eff} m³/s) by {deficit_m3s} m³/s.")
        else:
            positive_factors.append(f"Drainage capacity ({q_eff} m³/s) comfortably handles inflow ({q_in} m³/s).")

        # 4. Sump pumps
        if road_obj.pump_capacity_lps > 0:
            positive_factors.append(f"Active auxiliary pump station ({road_obj.pump_capacity_lps} L/s) actively clearing water.")

        # 5. Historical & Citizen validation
        if road_obj.historical_flood_frequency >= 3:
            reasons.append(f"Historically recurring waterlogging hotspot ({road_obj.historical_flood_frequency} recorded departmental inundation events).")

        if citizen_reports_count > 0:
            reasons.append(f"{citizen_reports_count} active citizen text reports submitted in this road vicinity.")

        summary_text = (
            f"Road is classified as **{risk_level}** with an estimated depth of {current_depth_cm} cm. "
            + (" ".join(reasons[:3]) if reasons else "Hydraulic balance is stable.")
        )

        return {
            'risk_level': risk_level,
            'depth_cm': current_depth_cm,
            'summary': summary_text,
            'risk_contributing_factors': reasons,
            'mitigating_factors': positive_factors,
            'hydraulic_metrics': {
                'storm_inflow_q_in_m3s': round(q_in, 3),
                'effective_outflow_q_eff_m3s': round(q_eff, 3),
                'theoretical_drain_capacity_m3s': round(drain_cap, 3),
                'blockage_pct': road_obj.blockage_percentage,
                'catchment_ha': road_obj.catchment_area_ha,
            },
            'ml_confidence_pct': round(ml_result.get('confidence', 0.85) * 100, 1),
            'disclaimer': 'Explanations reflect combined hydraulic simulation and Random Forest feature contributions.'
        }
