from django.contrib import admin
from .models import (
    City, PilotArea, DrainageSegment, RoadSegment,
    HistoricalFloodEvent, CitizenReport, IMDWeatherStation,
    WeatherObservation, DEMMetadata, HotspotMarker,
    Landmark, CitizenComplaint
)

@admin.register(City)
class CityAdmin(admin.ModelAdmin):
    list_display = ('name', 'state', 'center_lat', 'center_lon', 'created_at')
    search_fields = ('name', 'state')


@admin.register(PilotArea)
class PilotAreaAdmin(admin.ModelAdmin):
    list_display = ('name', 'city', 'center_lat', 'center_lon', 'is_active', 'data_source')
    list_filter = ('is_active', 'city')
    search_fields = ('name',)


@admin.register(DrainageSegment)
class DrainageSegmentAdmin(admin.ModelAdmin):
    list_display = ('drain_id', 'name', 'drain_type', 'width_m', 'depth_m', 'capacity_cusec', 'blockage_percentage', 'data_status')
    list_filter = ('drain_type', 'data_status', 'block_name')
    search_fields = ('drain_id', 'name', 'block_name')


@admin.register(RoadSegment)
class RoadSegmentAdmin(admin.ModelAdmin):
    list_display = ('road_id', 'name', 'pilot_area', 'elevation', 'slope', 'current_predicted_depth_cm', 'current_risk_level', 'data_status')
    list_filter = ('current_risk_level', 'pilot_area', 'data_status')
    search_fields = ('road_id', 'name', 'ward')


@admin.register(HistoricalFloodEvent)
class HistoricalFloodEventAdmin(admin.ModelAdmin):
    list_display = ('event_id', 'location', 'pilot_area', 'severity', 'observed_depth_cm', 'source', 'event_date')
    list_filter = ('severity', 'pilot_area', 'data_status')
    search_fields = ('location', 'source')


@admin.register(CitizenReport)
class CitizenReportAdmin(admin.ModelAdmin):
    list_display = ('report_id', 'category', 'severity', 'road_segment', 'flood_related', 'confidence_score', 'timestamp', 'status')
    list_filter = ('category', 'severity', 'flood_related', 'status')
    search_fields = ('description', 'report_id')


@admin.register(IMDWeatherStation)
class IMDWeatherStationAdmin(admin.ModelAdmin):
    list_display = ('station_id', 'name', 'city', 'last_rainfall_mm', 'last_updated')
    search_fields = ('station_id', 'name')


@admin.register(WeatherObservation)
class WeatherObservationAdmin(admin.ModelAdmin):
    list_display = ('pilot_area', 'timestamp', 'rainfall_mm', 'rainfall_probability', 'temperature_c', 'source')
    list_filter = ('pilot_area', 'source')


@admin.register(DEMMetadata)
class DEMMetadataAdmin(admin.ModelAdmin):
    list_display = ('pilot_area', 'source', 'resolution', 'min_elevation', 'max_elevation', 'is_real')


@admin.register(HotspotMarker)
class HotspotMarkerAdmin(admin.ModelAdmin):
    list_display = ('name', 'latitude', 'longitude', 'risk_level')


@admin.register(Landmark)
class LandmarkAdmin(admin.ModelAdmin):
    list_display = ('name', 'landmark_type', 'pilot_area')


@admin.register(CitizenComplaint)
class CitizenComplaintAdmin(admin.ModelAdmin):
    list_display = ('complaint_id', 'latitude', 'longitude', 'timestamp')
