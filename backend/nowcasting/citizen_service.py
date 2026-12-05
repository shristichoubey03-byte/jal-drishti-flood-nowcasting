import math
import re
from typing import Dict, List, Any, Optional, Tuple
from django.utils import timezone
from datetime import timedelta

class CitizenService:
    """
    Citizen Reporting Service.
    Handles:
      1. Spatial snapping to nearest monitored RoadSegment
      2. Lightweight NLP keyword classification for flood relevance and severity
      3. Supporting evidence aggregation for road risk confidence.
    """

    # Keyword rules for flood analysis
    HIGH_SEVERITY_KEYWORDS = [
        'knee deep', 'chest deep', 'submerged', 'stranded', 'impassable',
        'vehicles stuck', 'bus stuck', 'car float', 'dangerously high',
        'heavy waterlogging', 'severe flood', 'closed for traffic', 'drowning',
        'choked completely', 'catastrophic'
    ]

    MODERATE_SEVERITY_KEYWORDS = [
        'waterlogged', 'water stagnation', 'overflowing', 'choked',
        'traffic slow', 'half wheel', 'foot deep', 'pump broken',
        'standing water', 'drain overflow', 'clogged drain', 'open manhole'
    ]

    LOW_SEVERITY_KEYWORDS = [
        'puddle', 'slight water', 'slow drain', 'minor waterlogging',
        'damp', 'pothole water', 'splashing'
    ]

    NON_FLOOD_KEYWORDS = [
        'garbage', 'street light', 'noise', 'parking', 'cleanliness', 'encroachment'
    ]

    @classmethod
    def analyze_report_text(cls, text: str) -> Dict[str, Any]:
        """
        Lightweight rule-based NLP classifier to extract severity and flood relevance.
        """
        lower_text = text.lower()
        
        # Check non-flood
        is_flood_related = True
        for non_kw in cls.NON_FLOOD_KEYWORDS:
            if non_kw in lower_text and not any(kw in lower_text for kw in cls.MODERATE_SEVERITY_KEYWORDS + cls.HIGH_SEVERITY_KEYWORDS):
                is_flood_related = False
                break

        # Check severity keywords
        severity = 'MEDIUM'
        confidence = 0.80
        matched_keywords = []

        for kw in cls.HIGH_SEVERITY_KEYWORDS:
            if kw in lower_text:
                severity = 'HIGH'
                confidence = 0.95
                matched_keywords.append(kw)

        if severity != 'HIGH':
            for kw in cls.MODERATE_SEVERITY_KEYWORDS:
                if kw in lower_text:
                    severity = 'MEDIUM'
                    confidence = 0.85
                    matched_keywords.append(kw)

        if severity == 'MEDIUM' and not matched_keywords:
            for kw in cls.LOW_SEVERITY_KEYWORDS:
                if kw in lower_text:
                    severity = 'LOW'
                    confidence = 0.75
                    matched_keywords.append(kw)

        return {
            'flood_related': is_flood_related,
            'severity': severity,
            'confidence': confidence,
            'matched_keywords': matched_keywords,
            'analysis_method': 'Rule-Based Lexical Extraction (Prototype)'
        }

    @classmethod
    def find_nearest_road(cls, lat: float, lon: float, candidate_roads: List[Any]) -> Tuple[Optional[Any], float]:
        """
        Finds the nearest road segment to the given GPS coordinates.
        Returns (RoadSegment, distance_in_meters).
        """
        best_road = None
        min_dist_m = float('inf')

        for road in candidate_roads:
            coords_geojson = road.coordinates_geojson
            if not coords_geojson or 'coordinates' not in coords_geojson:
                continue

            coords = coords_geojson['coordinates']
            for pt in coords:
                pt_lon, pt_lat = pt[0], pt[1]
                dist = cls._haversine_distance_meters(lat, lon, pt_lat, pt_lon)
                if dist < min_dist_m:
                    min_dist_m = dist
                    best_road = road

        return best_road, round(min_dist_m, 1)

    @classmethod
    def get_recent_reports_for_road(cls, road_id: int, hours: int = 3) -> int:
        """Counts recent active citizen reports for a specific road within the time window."""
        from .models import CitizenReport
        cutoff = timezone.now() - timedelta(hours=hours)
        return CitizenReport.objects.filter(
            road_segment_id=road_id,
            timestamp__gte=cutoff,
            flood_related=True
        ).count()

    @staticmethod
    def _haversine_distance_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        """Computes great-circle distance between two GPS points in meters."""
        R = 6371000.0  # Earth radius in meters
        phi1 = math.radians(lat1)
        phi2 = math.radians(lat2)
        delta_phi = math.radians(lat2 - lat1)
        delta_lambda = math.radians(lon2 - lon1)

        a = math.sin(delta_phi / 2.0) ** 2 + \
            math.cos(phi1) * math.cos(phi2) * \
            math.sin(delta_lambda / 2.0) ** 2
        c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
        return R * c
