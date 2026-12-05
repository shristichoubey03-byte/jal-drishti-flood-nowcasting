import requests
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional

logger = logging.getLogger(__name__)

# In-memory cache for weather data
_WEATHER_CACHE: Dict[str, Dict[str, Any]] = {}
CACHE_TTL_SECONDS = 600  # 10 minutes

class WeatherService:
    """
    Weather Service handling Open-Meteo live API integration,
    0-3 hour precipitation forecast extraction, caching, and fallback handling.
    """

    OPEN_METEO_BASE_URL = "https://api.open-meteo.com/v1/forecast"

    @classmethod
    def get_weather_forecast(cls, lat: float, lon: float, pilot_area_id: Optional[int] = None) -> Dict[str, Any]:
        """
        Fetches live hourly weather from Open-Meteo for given coordinates.
        Returns normalized weather payload with current metrics and 0-3h series.
        """
        cache_key = f"{round(lat, 4)}_{round(lon, 4)}"
        now = datetime.now()

        # Check cache
        if cache_key in _WEATHER_CACHE:
            cached_entry = _WEATHER_CACHE[cache_key]
            if (now - cached_entry['cached_at']).total_seconds() < CACHE_TTL_SECONDS:
                logger.info(f"Serving cached Open-Meteo weather for ({lat}, {lon})")
                return cached_entry['data']

        params = {
            'latitude': lat,
            'longitude': lon,
            'current': 'temperature_2m,relative_humidity_2m,precipitation,rain,wind_speed_10m',
            'hourly': 'temperature_2m,relative_humidity_2m,precipitation,precipitation_probability,rain,wind_speed_10m',
            'forecast_days': 1,
            'timezone': 'Asia/Kolkata'
        }

        try:
            response = requests.get(cls.OPEN_METEO_BASE_URL, params=params, timeout=5)
            if response.status_code == 200:
                raw_data = response.json()
                parsed = cls._parse_open_meteo_response(raw_data, lat, lon)
                
                # Cache successful response
                _WEATHER_CACHE[cache_key] = {
                    'cached_at': now,
                    'data': parsed
                }
                return parsed
            else:
                logger.warning(f"Open-Meteo API returned status {response.status_code}. Using fallback.")
                return cls._get_synthetic_fallback(lat, lon, reason=f"API Status {response.status_code}")
        except Exception as e:
            logger.warning(f"Failed to fetch Open-Meteo weather: {e}. Using fallback.")
            return cls._get_synthetic_fallback(lat, lon, reason=str(e))

    @classmethod
    def _parse_open_meteo_response(cls, raw: Dict[str, Any], lat: float, lon: float) -> Dict[str, Any]:
        """Parses Open-Meteo response into Jal Drishti normalized format."""
        current_obj = raw.get('current', {})
        hourly_obj = raw.get('hourly', {})

        curr_temp = current_obj.get('temperature_2m', 29.0)
        curr_humidity = current_obj.get('relative_humidity_2m', 80.0)
        curr_precip = current_obj.get('precipitation', 0.0)
        curr_wind = current_obj.get('wind_speed_10m', 14.0)

        hourly_times = hourly_obj.get('time', [])
        hourly_precip = hourly_obj.get('precipitation', [])
        hourly_prob = hourly_obj.get('precipitation_probability', [])

        # Find closest current hour index
        current_time_str = current_obj.get('time', '')
        curr_idx = 0
        if current_time_str in hourly_times:
            curr_idx = hourly_times.index(current_time_str)

        # Build 0-3 hour series: now (0m), +30m, +1h, +2h, +3h
        h0_rain = hourly_precip[curr_idx] if curr_idx < len(hourly_precip) else curr_precip
        h1_rain = hourly_precip[curr_idx + 1] if curr_idx + 1 < len(hourly_precip) else h0_rain
        h2_rain = hourly_precip[curr_idx + 2] if curr_idx + 2 < len(hourly_precip) else h1_rain
        h3_rain = hourly_precip[curr_idx + 3] if curr_idx + 3 < len(hourly_precip) else h2_rain

        prob0 = hourly_prob[curr_idx] if curr_idx < len(hourly_prob) else 40.0
        prob1 = hourly_prob[curr_idx + 1] if curr_idx + 1 < len(hourly_prob) else prob0
        prob2 = hourly_prob[curr_idx + 2] if curr_idx + 2 < len(hourly_prob) else prob1
        prob3 = hourly_prob[curr_idx + 3] if curr_idx + 3 < len(hourly_prob) else prob2

        # 30m interpolation
        h30m_rain = round((h0_rain + h1_rain) / 2.0, 1)
        prob30m = round((prob0 + prob1) / 2.0, 0)

        forecast_series = [
            {'time_label': 'now', 'minutes_offset': 0, 'rainfall_mm_hr': float(h0_rain), 'rainfall_probability': float(prob0)},
            {'time_label': '30m', 'minutes_offset': 30, 'rainfall_mm_hr': float(h30m_rain), 'rainfall_probability': float(prob30m)},
            {'time_label': '1h', 'minutes_offset': 60, 'rainfall_mm_hr': float(h1_rain), 'rainfall_probability': float(prob1)},
            {'time_label': '2h', 'minutes_offset': 120, 'rainfall_mm_hr': float(h2_rain), 'rainfall_probability': float(prob2)},
            {'time_label': '3h', 'minutes_offset': 180, 'rainfall_mm_hr': float(h3_rain), 'rainfall_probability': float(prob3)},
        ]

        return {
            'timestamp': datetime.now().isoformat(),
            'latitude': lat,
            'longitude': lon,
            'source': 'Open-Meteo API',
            'data_status': 'REAL',
            'current': {
                'temperature_c': float(curr_temp),
                'humidity_pct': float(curr_humidity),
                'precipitation_mm': float(curr_precip),
                'wind_speed_kmh': float(curr_wind),
                'rain_intensity_mm_hr': float(h0_rain),
            },
            'forecast_series': forecast_series,
            'is_fallback': False
        }

    @classmethod
    def _get_synthetic_fallback(cls, lat: float, lon: float, reason: str = '') -> Dict[str, Any]:
        """Provides clearly labeled realistic fallback demo weather for SIH testing."""
        return {
            'timestamp': datetime.now().isoformat(),
            'latitude': lat,
            'longitude': lon,
            'source': f'Calibrated Demo Weather (Fallback: {reason})',
            'data_status': 'SYNTHETIC',
            'current': {
                'temperature_c': 27.5,
                'humidity_pct': 85.0,
                'precipitation_mm': 18.5,
                'wind_speed_kmh': 16.0,
                'rain_intensity_mm_hr': 22.0,
            },
            'forecast_series': [
                {'time_label': 'now', 'minutes_offset': 0, 'rainfall_mm_hr': 22.0, 'rainfall_probability': 85.0},
                {'time_label': '30m', 'minutes_offset': 30, 'rainfall_mm_hr': 35.0, 'rainfall_probability': 90.0},
                {'time_label': '1h', 'minutes_offset': 60, 'rainfall_mm_hr': 48.0, 'rainfall_probability': 95.0},
                {'time_label': '2h', 'minutes_offset': 120, 'rainfall_mm_hr': 28.0, 'rainfall_probability': 75.0},
                {'time_label': '3h', 'minutes_offset': 180, 'rainfall_mm_hr': 10.0, 'rainfall_probability': 40.0},
            ],
            'is_fallback': True
        }
