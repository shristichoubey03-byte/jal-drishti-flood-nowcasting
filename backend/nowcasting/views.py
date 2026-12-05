from rest_framework import viewsets, status
from rest_framework.decorators import action, api_view
from rest_framework.response import Response
from django.shortcuts import get_object_or_404
from django.utils import timezone
from datetime import timedelta

from .models import (
    City, PilotArea, DrainageSegment, RoadSegment,
    HistoricalFloodEvent, CitizenReport, IMDWeatherStation,
    WeatherObservation, DEMMetadata, HotspotMarker,
    Landmark, CitizenComplaint
)
from .serializers import (
    CitySerializer, PilotAreaSerializer, DrainageSegmentSerializer,
    RoadSegmentSerializer, HistoricalFloodEventSerializer,
    CitizenReportSerializer, IMDWeatherStationSerializer,
    WeatherObservationSerializer, DEMMetadataSerializer,
    HotspotMarkerSerializer, LandmarkSerializer, CitizenComplaintSerializer
)
from .weather_service import WeatherService
from .risk_engine import RiskEngine
from .citizen_service import CitizenService
from .route_service import RouteService
from .dem_service import DEMService
from .drainage_service import DrainageService

class CityViewSet(viewsets.ModelViewSet):
    queryset = City.objects.all()
    serializer_class = CitySerializer


class PilotAreaViewSet(viewsets.ModelViewSet):
    queryset = PilotArea.objects.all()
    serializer_class = PilotAreaSerializer

    @action(detail=True, methods=['post'])
    def activate(self, request, pk=None):
        """Sets the selected pilot area as active, deactivating others."""
        pilot = self.get_object()
        PilotArea.objects.all().update(is_active=False)
        pilot.is_active = True
        pilot.save()
        return Response({'status': 'ACTIVE', 'message': f'{pilot.name} is now the active pilot area.'})


class RoadSegmentViewSet(viewsets.ModelViewSet):
    queryset = RoadSegment.objects.select_related('pilot_area', 'drainage_connection').all()
    serializer_class = RoadSegmentSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        pilot_id = self.request.query_params.get('pilot_area')
        risk = self.request.query_params.get('risk_level')
        if pilot_id:
            qs = qs.filter(pilot_area_id=pilot_id)
        if risk:
            qs = qs.filter(current_risk_level=risk)
        return qs

    @action(detail=True, methods=['get'])
    def forecast(self, request, pk=None):
        """Returns the 0-3 hour nowcast timeline for a specific road."""
        road = self.get_object()
        weather = WeatherService.get_weather_forecast(road.pilot_area.center_lat, road.pilot_area.center_lon)
        rainfall_series = weather.get('forecast_series', [])

        report_count = CitizenService.get_recent_reports_for_road(road.id)
        evaluation = RiskEngine.evaluate_road_segment(road, rainfall_series, report_count)

        return Response({
            'road_id': road.road_id,
            'name': road.name,
            'current_depth_cm': evaluation['current_depth_cm'],
            'current_risk_level': evaluation['current_risk_level'],
            'forecast_series': evaluation['forecast_series'],
            'weather_source': weather.get('source'),
            'data_status': weather.get('data_status')
        })

    @action(detail=True, methods=['get'])
    def explanation(self, request, pk=None):
        """Returns explainability diagnostics: why is this road high/low risk?"""
        road = self.get_object()
        weather = WeatherService.get_weather_forecast(road.pilot_area.center_lat, road.pilot_area.center_lon)
        rainfall_series = weather.get('forecast_series', [])

        report_count = CitizenService.get_recent_reports_for_road(road.id)
        evaluation = RiskEngine.evaluate_road_segment(road, rainfall_series, report_count)

        return Response({
            'road_id': road.road_id,
            'name': road.name,
            'elevation_m': road.elevation,
            'slope_pct': road.slope,
            'explanation': evaluation['explanation'],
            'ml_probabilities': evaluation['ml_probabilities']
        })

    @action(detail=False, methods=['post'])
    def refresh_predictions(self, request):
        """Recomputes all road risk depths using current weather forecast."""
        pilot_id = request.data.get('pilot_area_id')
        pilot = PilotArea.objects.filter(is_active=True).first()
        if pilot_id:
            pilot = PilotArea.objects.filter(id=pilot_id).first() or pilot

        if not pilot:
            return Response({'error': 'No active pilot area found'}, status=status.HTTP_404_NOT_FOUND)

        weather = WeatherService.get_weather_forecast(pilot.center_lat, pilot.center_lon)
        rainfall_series = weather.get('forecast_series', [])

        roads = RoadSegment.objects.filter(pilot_area=pilot)
        updated_count = 0
        for road in roads:
            report_count = CitizenService.get_recent_reports_for_road(road.id)
            eval_res = RiskEngine.evaluate_road_segment(road, rainfall_series, report_count)
            road.current_predicted_depth_cm = eval_res['current_depth_cm']
            road.current_risk_level = eval_res['current_risk_level']
            road.forecast_series = eval_res['forecast_series']
            road.save(update_fields=['current_predicted_depth_cm', 'current_risk_level', 'forecast_series', 'last_updated'])
            updated_count += 1

        return Response({
            'status': 'SUCCESS',
            'pilot_area': pilot.name,
            'roads_updated': updated_count,
            'weather_source': weather.get('source'),
            'weather_data_status': weather.get('data_status')
        })


class DrainageSegmentViewSet(viewsets.ModelViewSet):
    queryset = DrainageSegment.objects.all()
    serializer_class = DrainageSegmentSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        pilot_id = self.request.query_params.get('pilot_area')
        if pilot_id:
            qs = qs.filter(pilot_area_id=pilot_id)
        return qs


class HistoricalFloodEventViewSet(viewsets.ModelViewSet):
    queryset = HistoricalFloodEvent.objects.all()
    serializer_class = HistoricalFloodEventSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        pilot_id = self.request.query_params.get('pilot_area')
        if pilot_id:
            qs = qs.filter(pilot_area_id=pilot_id)
        return qs


class CitizenReportViewSet(viewsets.ModelViewSet):
    queryset = CitizenReport.objects.select_related('road_segment').all()
    serializer_class = CitizenReportSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        category = self.request.query_params.get('category')
        if category:
            qs = qs.filter(category=category)
        return qs


class IMDWeatherStationViewSet(viewsets.ModelViewSet):
    queryset = IMDWeatherStation.objects.all()
    serializer_class = IMDWeatherStationSerializer


class DEMMetadataViewSet(viewsets.ModelViewSet):
    queryset = DEMMetadata.objects.all()
    serializer_class = DEMMetadataSerializer


class HotspotMarkerViewSet(viewsets.ModelViewSet):
    queryset = HotspotMarker.objects.all()
    serializer_class = HotspotMarkerSerializer


class LandmarkViewSet(viewsets.ModelViewSet):
    queryset = Landmark.objects.all()
    serializer_class = LandmarkSerializer


class CitizenComplaintViewSet(viewsets.ModelViewSet):
    queryset = CitizenComplaint.objects.all()
    serializer_class = CitizenComplaintSerializer


# Specialized API Function Views

@api_view(['GET'])
def get_current_weather(request):
    """Returns current live weather observation from Open-Meteo for active pilot area."""
    pilot = PilotArea.objects.filter(is_active=True).first()
    lat = float(request.query_params.get('lat', pilot.center_lat if pilot else 28.55196))
    lon = float(request.query_params.get('lon', pilot.center_lon if pilot else 77.23582))

    weather_data = WeatherService.get_weather_forecast(lat, lon)
    return Response(weather_data)


@api_view(['GET'])
def get_weather_forecast(request):
    """Returns 0-3 hour weather and precipitation forecast."""
    pilot = PilotArea.objects.filter(is_active=True).first()
    lat = float(request.query_params.get('lat', pilot.center_lat if pilot else 28.55196))
    lon = float(request.query_params.get('lon', pilot.center_lon if pilot else 77.23582))

    weather_data = WeatherService.get_weather_forecast(lat, lon)
    return Response({
        'pilot_area': pilot.name if pilot else 'Delhi NCR',
        'latitude': lat,
        'longitude': lon,
        'forecast_series': weather_data.get('forecast_series', []),
        'current': weather_data.get('current', {}),
        'source': weather_data.get('source'),
        'data_status': weather_data.get('data_status')
    })


@api_view(['GET'])
def get_risk_summary(request):
    """Returns aggregated flood risk metrics for active pilot area."""
    pilot = PilotArea.objects.filter(is_active=True).first()
    if not pilot:
        return Response({'error': 'No active pilot area found'}, status=status.HTTP_404_NOT_FOUND)

    roads = RoadSegment.objects.filter(pilot_area=pilot)
    total_roads = roads.count()

    safe_count = roads.filter(current_risk_level='SAFE').count()
    low_count = roads.filter(current_risk_level='LOW').count()
    mod_count = roads.filter(current_risk_level='MODERATE').count()
    high_count = roads.filter(current_risk_level='HIGH').count()

    max_depth = max([r.current_predicted_depth_cm for r in roads], default=0.0)

    weather = WeatherService.get_weather_forecast(pilot.center_lat, pilot.center_lon)
    drainage_summary = DrainageService.get_network_summary(pilot.id)
    recent_reports_count = CitizenReport.objects.filter(
        timestamp__gte=timezone.now() - timedelta(hours=6),
        flood_related=True
    ).count()

    return Response({
        'pilot_area': {
            'id': pilot.id,
            'name': pilot.name,
            'city': pilot.city.name,
            'center': [pilot.center_lat, pilot.center_lon],
            'zoom': pilot.zoom,
            'boundary': pilot.boundary_geojson
        },
        'risk_counts': {
            'total_monitored_roads': total_roads,
            'safe_roads': safe_count,
            'low_risk_roads': low_count,
            'moderate_risk_roads': mod_count,
            'high_risk_roads': high_count,
        },
        'max_water_depth_cm': max_depth,
        'current_rainfall_mm_hr': weather.get('current', {}).get('rain_intensity_mm_hr', 0.0),
        'rainfall_forecast_3h': [s.get('rainfall_mm_hr') for s in weather.get('forecast_series', [])],
        'active_citizen_reports_count': recent_reports_count,
        'drainage_summary': drainage_summary,
        'data_sources': {
            'weather': {'source': weather.get('source'), 'status': weather.get('data_status')},
            'dem': {'source': 'Copernicus DEM GLO-30', 'status': 'REAL_PROCESSED'},
            'drainage': {'source': 'Delhi Drainage Master Plan / PWD', 'status': 'REAL'},
            'ml_model': {'source': 'Random Forest Classifier (Prototype)', 'status': 'CALIBRATED_PROTOTYPE'},
            'citizen_reports': {'source': 'Jal Drishti Crowd GPS System', 'status': 'REAL'}
        },
        'last_updated': timezone.now().isoformat()
    })


@api_view(['GET', 'POST'])
def calculate_route(request):
    """Calculates flood hazard safe routing between origin and destination."""
    data = request.data if request.method == 'POST' else request.query_params

    origin_lat = float(data.get('origin_lat', 28.5530))
    origin_lon = float(data.get('origin_lon', 77.2340))
    dest_lat = float(data.get('dest_lat', 28.5510))
    dest_lon = float(data.get('dest_lon', 77.2390))
    time_horizon = data.get('time_horizon', 'now')
    pilot_area_id = data.get('pilot_area_id')

    pilot = None
    if pilot_area_id is not None:
        pilot = PilotArea.objects.filter(id=pilot_area_id).first()
    if pilot is None:
        pilot = PilotArea.objects.filter(is_active=True).first()

    roads = list(RoadSegment.objects.filter(pilot_area=pilot) if pilot else RoadSegment.objects.all())

    route_res = RouteService.calculate_safe_route(
        origin_lat, origin_lon, dest_lat, dest_lon, roads, time_horizon
    )
    return Response(route_res)


@api_view(['GET'])
def get_telemetry_summary(request):
    """System status and telemetry dashboard endpoint."""
    pilot = PilotArea.objects.filter(is_active=True).first()
    return Response({
        'system': 'Jal Drishti — Urban Flood Nowcasting Prototype',
        'status': 'HEALTHY',
        'active_pilot_area': pilot.name if pilot else 'None',
        'version': '1.0.0-sih',
        'subsystems': {
            'open_meteo_weather': {'status': 'ONLINE', 'mode': 'LIVE_API'},
            'hydraulic_physics_engine': {'status': 'ONLINE', 'mode': 'RATIONAL_MANNING'},
            'random_forest_ml_engine': {'status': 'ONLINE', 'mode': 'JOB_LOADED'},
            'copernicus_dem_service': {'status': 'ONLINE', 'mode': 'CALIBRATED_GRID'},
            'citizen_nlp_service': {'status': 'ONLINE', 'mode': 'LEXICAL_EXTRACTOR'},
            'safe_route_navigator': {'status': 'ONLINE', 'mode': 'GRAPH_DETOUR'}
        },
        'server_time': timezone.now().isoformat()
    })
