from django.db import models
from django.utils import timezone
import uuid

class DataStatus(models.TextChoices):
    REAL = 'REAL', 'Real / Directly Sourced'
    DERIVED = 'DERIVED', 'Derived / Calculated'
    SYNTHETIC = 'SYNTHETIC', 'Synthetic / Calibrated Prototype'
    FUTURE = 'FUTURE', 'Future / Department Access Required'
    UNKNOWN = 'UNKNOWN', 'Unknown'


class RiskLevel(models.TextChoices):
    SAFE = 'SAFE', 'Safe (<10 cm)'
    LOW = 'LOW', 'Low (10-25 cm)'
    MODERATE = 'MODERATE', 'Moderate (25-50 cm)'
    HIGH = 'HIGH', 'High (≥50 cm)'


class ReportCategory(models.TextChoices):
    WATERLOGGING = 'WATERLOGGING', 'Road Waterlogging'
    DRAIN_CLOGGED = 'DRAIN_CLOGGED', 'Drain Clogged / Overflowing'
    ROAD_DAMAGE = 'ROAD_DAMAGE', 'Road Damage / Potholes'
    OPEN_MANHOLE = 'OPEN_MANHOLE', 'Open / Dangerous Manhole'
    PUMP_FAILURE = 'PUMP_FAILURE', 'Pump House Failure'
    OTHER = 'OTHER', 'Other Incident'


class ReportSeverity(models.TextChoices):
    LOW = 'LOW', 'Low'
    MEDIUM = 'MEDIUM', 'Medium'
    HIGH = 'HIGH', 'High'
    CRITICAL = 'CRITICAL', 'Critical'


class City(models.Model):
    name = models.CharField(max_length=100, unique=True)
    state = models.CharField(max_length=100, default='Delhi')
    country = models.CharField(max_length=100, default='India')
    center_lat = models.FloatField(default=28.6139)
    center_lon = models.FloatField(default=77.2090)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = 'Cities'
        indexes = [
            models.Index(fields=['name']),
        ]

    def __str__(self):
        return f"{self.name}, {self.state}"


class PilotArea(models.Model):
    name = models.CharField(max_length=150, unique=True)
    city = models.ForeignKey(City, on_delete=models.CASCADE, related_name='pilot_areas')
    boundary_geojson = models.JSONField(
        help_text="GeoJSON Polygon/MultiPolygon of the pilot area boundary"
    )
    center_lat = models.FloatField(help_text="Center Latitude for Map Focus")
    center_lon = models.FloatField(help_text="Center Longitude for Map Focus")
    zoom = models.IntegerField(default=14)
    description = models.TextField(blank=True, default='')
    data_source = models.CharField(max_length=200, default='Municipal Master Plan / OpenStreetMap')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=['name']),
            models.Index(fields=['is_active']),
        ]

    def __str__(self):
        return f"{self.name} ({self.city.name})"


class DrainageSegment(models.Model):
    drain_id = models.CharField(max_length=50, unique=True)
    name = models.CharField(max_length=150)
    drain_type = models.CharField(max_length=100, default='Box Drain')
    pilot_area = models.ForeignKey(PilotArea, on_delete=models.SET_NULL, null=True, blank=True, related_name='drains')
    coordinates_geojson = models.JSONField(
        help_text="GeoJSON LineString or Point representing drain path or node"
    )
    width_m = models.FloatField(default=1.12, help_text="Drain width in meters")
    depth_m = models.FloatField(default=1.20, help_text="Drain depth in meters")
    length_m = models.FloatField(default=500.0, help_text="Drain length in meters")
    manning_n = models.FloatField(default=0.015, help_text="Manning roughness coefficient (0.013-0.020 for concrete)")
    slope = models.FloatField(default=0.001, help_text="Bed slope (m/m)")
    capacity_cusec = models.FloatField(default=25.0, help_text="Hydraulic capacity in cusecs or m3/s")
    outfall = models.CharField(max_length=150, blank=True, default='Yamuna River Basin')
    pump_capacity_lps = models.FloatField(default=0.0, help_text="Connected pump discharge in L/s")
    blockage_percentage = models.FloatField(default=15.0, help_text="Current siltation / blockage percentage (0-100)")
    block_name = models.CharField(max_length=100, blank=True, default='Alipur Block')
    material = models.CharField(max_length=100, default='Concrete')
    source = models.CharField(max_length=200, default='Delhi Drainage Master Plan / PWD')
    data_status = models.CharField(
        max_length=20,
        choices=DataStatus.choices,
        default=DataStatus.REAL
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=['drain_id']),
            models.Index(fields=['name']),
        ]

    def __str__(self):
        return f"{self.name} [{self.drain_id}] ({self.data_status})"


class RoadSegment(models.Model):
    road_id = models.CharField(max_length=50, unique=True)
    name = models.CharField(max_length=150)
    road_type = models.CharField(max_length=100, default='Arterial')
    ward = models.CharField(max_length=100, blank=True, default='Ward 14')
    pilot_area = models.ForeignKey(PilotArea, on_delete=models.CASCADE, related_name='roads')
    coordinates_geojson = models.JSONField(
        help_text="GeoJSON LineString format: {'type': 'LineString', 'coordinates': [[lon, lat], ...]}"
    )
    
    # Terrain & Catchment Properties
    elevation = models.FloatField(default=215.0, help_text="Mean elevation in meters (from DEM)")
    slope = models.FloatField(default=0.5, help_text="Terrain slope in degrees or %")
    catchment_area_ha = models.FloatField(default=2.5, help_text="Contributing catchment area in Hectares")
    runoff_coefficient = models.FloatField(default=0.85, help_text="Rational Runoff Coefficient C (0.7-0.9 for urban)")
    road_surface_area_sqm = models.FloatField(default=4500.0, help_text="Road pavement surface area in m2")
    
    # Drainage Connections
    drainage_connection = models.ForeignKey(
        DrainageSegment,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='connected_roads'
    )
    drain_width = models.FloatField(default=1.12, help_text="Effective drain width in meters")
    drain_depth = models.FloatField(default=1.20, help_text="Effective drain depth in meters")
    manning_n = models.FloatField(default=0.015, help_text="Manning roughness coefficient")
    pump_capacity_lps = models.FloatField(default=0.0, help_text="Installed dewatering pump capacity (L/s)")
    blockage_percentage = models.FloatField(default=20.0, help_text="Silt / debris blockage percentage (0-100)")
    outfall = models.CharField(max_length=150, blank=True, default='Primary Storm Drain')
    historical_flood_frequency = models.IntegerField(default=1, help_text="Historical waterlogging events count")
    
    # Nowcast Predictions & State
    current_predicted_depth_cm = models.FloatField(default=0.0, help_text="Computed waterlogging depth (cm)")
    current_risk_level = models.CharField(
        max_length=20,
        choices=RiskLevel.choices,
        default=RiskLevel.SAFE
    )
    forecast_series = models.JSONField(
        default=dict,
        blank=True,
        help_text="0-3h Forecast series: { 'now': {...}, '30m': {...}, '1h': {...}, '2h': {...}, '3h': {...} }"
    )
    
    data_status = models.CharField(
        max_length=20,
        choices=DataStatus.choices,
        default=DataStatus.REAL
    )
    last_updated = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['road_id']),
            models.Index(fields=['name']),
            models.Index(fields=['current_risk_level']),
        ]

    def __str__(self):
        return f"{self.name} ({self.road_id}) - {self.current_risk_level}"


class HistoricalFloodEvent(models.Model):
    event_id = models.CharField(max_length=50, unique=True, default=uuid.uuid4)
    location = models.CharField(max_length=200)
    road_segment = models.ForeignKey(
        RoadSegment,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='historical_events'
    )
    pilot_area = models.ForeignKey(PilotArea, on_delete=models.CASCADE, related_name='historical_events')
    latitude = models.FloatField()
    longitude = models.FloatField()
    event_date = models.DateTimeField(null=True, blank=True)
    observed_depth_cm = models.FloatField(null=True, blank=True, help_text="Observed water depth if officially recorded")
    severity = models.CharField(max_length=50, default='MODERATE')
    source = models.CharField(max_length=200, default='Delhi Drainage Master Plan / Traffic Police Advisory')
    description = models.TextField(blank=True, default='')
    data_status = models.CharField(
        max_length=20,
        choices=DataStatus.choices,
        default=DataStatus.REAL
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=['latitude', 'longitude']),
            models.Index(fields=['event_date']),
        ]

    def __str__(self):
        return f"{self.location} ({self.event_date or 'Historical'}) - {self.severity}"


class CitizenReport(models.Model):
    report_id = models.CharField(max_length=50, unique=True, default=uuid.uuid4)
    description = models.TextField(help_text="Citizen description of flood or drainage issue")
    category = models.CharField(
        max_length=30,
        choices=ReportCategory.choices,
        default=ReportCategory.WATERLOGGING
    )
    severity = models.CharField(
        max_length=20,
        choices=ReportSeverity.choices,
        default=ReportSeverity.MEDIUM
    )
    latitude = models.FloatField()
    longitude = models.FloatField()
    road_segment = models.ForeignKey(
        RoadSegment,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='citizen_reports'
    )
    timestamp = models.DateTimeField(default=timezone.now)
    flood_related = models.BooleanField(default=True)
    confidence_score = models.FloatField(default=0.85, help_text="NLP/Keyword confidence score")
    upvotes = models.IntegerField(default=1)
    status = models.CharField(max_length=30, default='SUBMITTED')

    class Meta:
        ordering = ['-timestamp']
        indexes = [
            models.Index(fields=['latitude', 'longitude']),
            models.Index(fields=['timestamp']),
            models.Index(fields=['category']),
        ]

    def __str__(self):
        return f"Report {self.report_id[:8]} - {self.category} ({self.severity})"


class IMDWeatherStation(models.Model):
    station_id = models.CharField(max_length=50, unique=True)
    name = models.CharField(max_length=150)
    city = models.ForeignKey(City, on_delete=models.CASCADE, related_name='imd_stations')
    latitude = models.FloatField()
    longitude = models.FloatField()
    last_rainfall_mm = models.FloatField(default=0.0)
    last_updated = models.DateTimeField(default=timezone.now)
    data_status = models.CharField(
        max_length=20,
        choices=DataStatus.choices,
        default=DataStatus.REAL
    )

    def __str__(self):
        return f"IMD Station: {self.name} ({self.station_id})"


class WeatherObservation(models.Model):
    timestamp = models.DateTimeField(default=timezone.now)
    pilot_area = models.ForeignKey(PilotArea, on_delete=models.CASCADE, related_name='weather_observations')
    rainfall_mm = models.FloatField(default=0.0, help_text="Rainfall intensity in mm/hr")
    rainfall_probability = models.FloatField(default=0.0, help_text="Precipitation probability %")
    temperature_c = models.FloatField(default=28.0)
    humidity_pct = models.FloatField(default=75.0)
    wind_speed_kmh = models.FloatField(default=12.0)
    source = models.CharField(max_length=100, default='Open-Meteo API')
    data_status = models.CharField(
        max_length=20,
        choices=DataStatus.choices,
        default=DataStatus.REAL
    )

    class Meta:
        ordering = ['-timestamp']
        indexes = [
            models.Index(fields=['timestamp']),
        ]

    def __str__(self):
        return f"{self.pilot_area.name} Weather @ {self.timestamp}: {self.rainfall_mm} mm/h"


class DEMMetadata(models.Model):
    pilot_area = models.OneToOneField(PilotArea, on_delete=models.CASCADE, related_name='dem_metadata')
    source = models.CharField(max_length=150, default='Copernicus DEM GLO-30')
    resolution = models.CharField(max_length=50, default='30m x 30m')
    min_elevation = models.FloatField(default=205.0)
    max_elevation = models.FloatField(default=230.0)
    mean_slope = models.FloatField(default=1.2)
    is_real = models.BooleanField(default=True)
    file_path = models.CharField(max_length=300, blank=True, default='')
    last_processed = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"DEM for {self.pilot_area.name} ({self.source} - Real: {self.is_real})"


# Backward Compatibility Models
class HotspotMarker(models.Model):
    """Legacy compatibility model for historical hotspots."""
    name = models.CharField(max_length=150)
    latitude = models.FloatField()
    longitude = models.FloatField()
    risk_level = models.CharField(max_length=20, default='HIGH')
    description = models.TextField(blank=True, default='')

    def __str__(self):
        return self.name


class Landmark(models.Model):
    """Important reference landmarks in pilot areas."""
    name = models.CharField(max_length=150)
    landmark_type = models.CharField(max_length=100, default='Metro Station')
    latitude = models.FloatField()
    longitude = models.FloatField()
    pilot_area = models.ForeignKey(PilotArea, on_delete=models.CASCADE, related_name='landmarks', null=True, blank=True)

    def __str__(self):
        return f"{self.name} ({self.landmark_type})"


class CitizenComplaint(models.Model):
    """Legacy alias model for Citizen Complaint."""
    complaint_id = models.CharField(max_length=50, default=uuid.uuid4)
    text = models.TextField()
    latitude = models.FloatField()
    longitude = models.FloatField()
    timestamp = models.DateTimeField(default=timezone.now)

    def __str__(self):
        return f"Complaint {self.complaint_id}"
