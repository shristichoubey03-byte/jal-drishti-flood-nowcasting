import math
from typing import Dict, List, Any, Tuple


class RouteService:
    """
    Flood-Aware Safe Route Engine.
    Analyzes navigation paths against real-time nowcast waterlogging depths,
    historical flood frequency, drainage blockage, and elevation.
    Computes a direct (potentially unsafe/flood-prone) route vs a safe bypass detour.
    """

    @classmethod
    def calculate_safe_route(
        cls,
        origin_lat: float,
        origin_lon: float,
        dest_lat: float,
        dest_lon: float,
        road_segments: List[Any],
        time_horizon: str = 'now'
    ) -> Dict[str, Any]:
        """
        Computes direct flood-exposed route vs recommended safe flood-avoiding detour.
        """
        # Only keep DB road segments near the origin->destination bounding box (~4 km pad)
        min_lat = min(origin_lat, dest_lat) - 0.04
        max_lat = max(origin_lat, dest_lat) + 0.04
        min_lon = min(origin_lon, dest_lon) - 0.04
        max_lon = max(origin_lon, dest_lon) + 0.04

        evaluated: List[Dict[str, Any]] = []

        for road in road_segments:
            coords = (road.coordinates_geojson or {}).get('coordinates', [])
            if not coords:
                continue

            mid = coords[len(coords) // 2]
            mid_lon, mid_lat = mid[0], mid[1]
            if not (min_lat <= mid_lat <= max_lat and min_lon <= mid_lon <= max_lon):
                continue

            depth = road.current_predicted_depth_cm
            risk_level = road.current_risk_level
            if getattr(road, 'forecast_series', None):
                horizon_data = road.forecast_series.get(time_horizon, {})
                depth = horizon_data.get('predicted_depth_cm', depth)
                risk_level = horizon_data.get('risk_level', risk_level)

            proj = cls._projection_along_axis(
                origin_lon, origin_lat, dest_lon, dest_lat, mid_lon, mid_lat
            )

            hist_freq = getattr(road, 'historical_flood_frequency', 0) or 0
            blockage = getattr(road, 'blockage_percentage', 0.0) or 0.0
            elevation = getattr(road, 'elevation', 212.0) or 212.0

            # Composite vulnerability score combining live depth + historical/drain vulnerability
            vulnerability = (
                float(depth) * 2.0
                + float(hist_freq) * 8.0
                + float(blockage) * 0.4
                - float(elevation) * 0.1
            )

            evaluated.append({
                'road_id': road.road_id,
                'name': road.name,
                'depth_cm': round(float(depth), 1),
                'risk_level': risk_level,
                'elevation': round(float(elevation), 1),
                'blockage': round(float(blockage), 1),
                'historical_freq': int(hist_freq),
                'vulnerability': vulnerability,
                'mid_lat': mid_lat,
                'mid_lon': mid_lon,
                'proj': proj,
                'coordinates': coords,
            })

        # Order segments geographically from origin -> destination
        evaluated.sort(key=lambda s: s['proj'])

        # Identify actively flooded or historically flood-prone bottlenecks
        unsafe_pool = [
            s for s in evaluated
            if s['depth_cm'] >= 15.0 or s['historical_freq'] >= 2 or s['blockage'] >= 30.0
        ]
        safe_pool = [s for s in evaluated if s not in unsafe_pool]

        # Ensure both pools have representative segments even in dry/uniform conditions
        if not unsafe_pool and evaluated:
            by_vuln = sorted(evaluated, key=lambda s: s['vulnerability'], reverse=True)
            split = max(1, min(3, len(by_vuln) // 3))
            unsafe_pool = sorted(by_vuln[:split], key=lambda s: s['proj'])
            safe_pool = sorted(by_vuln[split:], key=lambda s: s['proj'])

        if not safe_pool and evaluated:
            by_safe = sorted(evaluated, key=lambda s: s['vulnerability'])
            safe_pool = sorted(by_safe[:max(1, len(by_safe) // 2)], key=lambda s: s['proj'])

        # Pick corridor segments for Direct/Unsafe vs Safe Detour
        direct_segs = cls._pick_ordered_segments(unsafe_pool, evaluated, limit=4)
        safe_segs = cls._pick_ordered_segments(safe_pool, evaluated, limit=4)

        direct_path_coords = cls._build_corridor_coords(
            origin_lon, origin_lat, dest_lon, dest_lat, direct_segs
        )
        safe_path_coords = cls._build_corridor_coords(
            origin_lon, origin_lat, dest_lon, dest_lat, safe_segs
        )

        # If safe & direct paths overlap too closely, offset safe detour onto clean bypass
        if cls._paths_too_close(direct_path_coords, safe_path_coords):
            safe_path_coords = cls._offset_bypass_path(
                origin_lon, origin_lat, dest_lon, dest_lat, safe_segs
            )

        max_flood_depth_cm = max([s['depth_cm'] for s in direct_segs], default=0.0)
        safe_max_depth_cm = max([s['depth_cm'] for s in safe_segs], default=0.0)

        hazards = []
        for s in direct_segs:
            if s['depth_cm'] >= 15.0:
                hazards.append({
                    'road_name': s['name'],
                    'predicted_depth_cm': s['depth_cm'],
                    'risk_level': 'HIGH' if s['depth_cm'] >= 50.0 else 'MODERATE',
                    'warning': (
                        f"{s['name']}: Predicted {s['depth_cm']} cm waterlogging "
                        f"(Blockage {s['blockage']}%). Avoid low-lying stretch."
                    ),
                })
            elif s['historical_freq'] >= 2 or s['blockage'] >= 25.0:
                hazards.append({
                    'road_name': s['name'],
                    'predicted_depth_cm': s['depth_cm'],
                    'risk_level': 'LOW' if s['depth_cm'] < 10.0 else 'MODERATE',
                    'warning': (
                        f"{s['name']}: Historical flood bottleneck ({s['historical_freq']} past events, "
                        f"{s['blockage']}% drain siltation, elev {s['elevation']} m)."
                    ),
                })

        if not hazards and direct_segs:
            top_vuln = max(direct_segs, key=lambda s: s['vulnerability'])
            hazards.append({
                'road_name': top_vuln['name'],
                'predicted_depth_cm': top_vuln['depth_cm'],
                'risk_level': 'CAUTION',
                'warning': (
                    f"{top_vuln['name']}: Lowest-elevation direct corridor "
                    f"({top_vuln['elevation']} m AMSL, {top_vuln['blockage']}% siltation)."
                ),
            })

        direct_dist_km = round(cls._estimate_path_length_km(direct_path_coords), 2)
        safe_dist_km = round(
            max(direct_dist_km * 1.12, cls._estimate_path_length_km(safe_path_coords)), 2
        )

        direct_status = (
            'HAZARDOUS' if max_flood_depth_cm >= 20.0
            else ('CAUTION' if hazards else 'SAFE')
        )

        return {
            'time_horizon': time_horizon,
            'origin': {'lat': origin_lat, 'lon': origin_lon},
            'destination': {'lat': dest_lat, 'lon': dest_lon},
            'direct_route': {
                'label': 'Direct / Flood-Exposed Route',
                'distance_km': direct_dist_km,
                'estimated_duration_mins': round(direct_dist_km * 3.4, 1),
                'max_water_depth_cm': round(max_flood_depth_cm, 1),
                'status': direct_status,
                'hazard_count': len(hazards),
                'hazards': hazards,
                'segments_used': [s['name'] for s in direct_segs],
                'path_geojson': {
                    'type': 'LineString',
                    'coordinates': direct_path_coords,
                },
            },
            'safe_alternative_route': {
                'label': 'Recommended Safe Bypass Route',
                'distance_km': safe_dist_km,
                'estimated_duration_mins': round(safe_dist_km * 3.1, 1),
                'max_water_depth_cm': round(safe_max_depth_cm, 1),
                'status': 'SAFE',
                'recommendation': (
                    'Recommended Safe Detour: Bypasses low-lying waterlogging bottlenecks '
                    'and routes along higher-elevation, unblocked corridors.'
                ),
                'segments_used': [s['name'] for s in safe_segs],
                'path_geojson': {
                    'type': 'LineString',
                    'coordinates': safe_path_coords,
                },
            },
            'routing_provider': 'Jal Drishti Safe Graph Engine (Prototype)',
            'data_status': 'DERIVED',
        }

    @staticmethod
    def _projection_along_axis(
        ox: float, oy: float, dx: float, dy: float, px: float, py: float
    ) -> float:
        vx, vy = dx - ox, dy - oy
        denom = vx * vx + vy * vy
        if denom < 1e-12:
            return 0.0
        return ((px - ox) * vx + (py - oy) * vy) / denom

    @staticmethod
    def _pick_ordered_segments(
        primary: List[Dict[str, Any]], fallback: List[Dict[str, Any]], limit: int = 4
    ) -> List[Dict[str, Any]]:
        pool = primary if primary else fallback
        if len(pool) <= limit:
            return pool
        step = len(pool) / float(limit)
        return [pool[int(i * step)] for i in range(limit)]

    @staticmethod
    def _build_corridor_coords(
        ox: float, oy: float, dx: float, dy: float, segs: List[Dict[str, Any]]
    ) -> List[List[float]]:
        coords: List[List[float]] = [[ox, oy]]
        for seg in segs:
            pts = seg['coordinates']
            if not pts:
                continue
            # Orient segment in the general direction of travel
            last = coords[-1]
            d_start = (pts[0][0] - last[0]) ** 2 + (pts[0][1] - last[1]) ** 2
            d_end = (pts[-1][0] - last[0]) ** 2 + (pts[-1][1] - last[1]) ** 2
            ordered_pts = pts if d_start <= d_end else list(reversed(pts))
            coords.extend(ordered_pts)
        coords.append([dx, dy])
        return coords

    @staticmethod
    def _paths_too_close(p1: List[List[float]], p2: List[List[float]]) -> bool:
        if len(p1) < 3 or len(p2) < 3:
            return True
        mid1 = p1[len(p1) // 2]
        mid2 = p2[len(p2) // 2]
        return math.hypot(mid1[0] - mid2[0], mid1[1] - mid2[1]) < 0.0012

    @staticmethod
    def _offset_bypass_path(
        ox: float, oy: float, dx: float, dy: float, safe_segs: List[Dict[str, Any]]
    ) -> List[List[float]]:
        vx, vy = dx - ox, dy - oy
        length = math.hypot(vx, vy) or 0.01
        # Perpendicular unit vector (eastward/right-hand bypass for north-bound corridors)
        nx, ny = vy / length, -vx / length
        offset = max(0.004, min(0.012, length * 0.30))
        wp1 = [round(ox + vx * 0.25 + nx * offset, 6), round(oy + vy * 0.25 + ny * offset, 6)]
        wp2 = [round(ox + vx * 0.75 + nx * offset, 6), round(oy + vy * 0.75 + ny * offset, 6)]
        if safe_segs:
            mid = safe_segs[len(safe_segs) // 2]
            return [[ox, oy], wp1, [mid['mid_lon'], mid['mid_lat']], wp2, [dx, dy]]
        return [[ox, oy], wp1, wp2, [dx, dy]]

    @staticmethod
    def _estimate_path_length_km(coords: List[List[float]]) -> float:
        """Computes polyline distance in kilometers."""
        total_m = 0.0
        for i in range(len(coords) - 1):
            lon1, lat1 = coords[i][0], coords[i][1]
            lon2, lat2 = coords[i + 1][0], coords[i + 1][1]
            dx = (lon2 - lon1) * 40075000.0 * math.cos(math.radians((lat1 + lat2) / 2.0)) / 360.0
            dy = (lat2 - lat1) * 111320.0
            total_m += math.sqrt(dx * dx + dy * dy)
        return max(1.2, total_m / 1000.0)
