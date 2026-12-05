from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    CityViewSet, PilotAreaViewSet, RoadSegmentViewSet,
    DrainageSegmentViewSet, HistoricalFloodEventViewSet,
    CitizenReportViewSet, IMDWeatherStationViewSet,
    DEMMetadataViewSet, HotspotMarkerViewSet,
    LandmarkViewSet, CitizenComplaintViewSet,
    get_current_weather, get_weather_forecast,
    get_risk_summary, calculate_route, get_telemetry_summary
)

router = DefaultRouter()
router.register(r'cities', CityViewSet)
router.register(r'pilot-areas', PilotAreaViewSet)
router.register(r'roads', RoadSegmentViewSet)
router.register(r'drainage', DrainageSegmentViewSet)
router.register(r'historical-events', HistoricalFloodEventViewSet)
router.register(r'citizen-reports', CitizenReportViewSet)
router.register(r'imd/stations', IMDWeatherStationViewSet)
router.register(r'dem', DEMMetadataViewSet)
router.register(r'hotspots', HotspotMarkerViewSet)
router.register(r'landmarks', LandmarkViewSet)
router.register(r'complaints', CitizenComplaintViewSet)

urlpatterns = [
    # Router endpoints
    path('', include(router.urls)),

    # Domain specific and nowcast endpoints
    path('weather/current/', get_current_weather, name='weather_current'),
    path('weather/forecast/', get_weather_forecast, name='weather_forecast'),
    path('risk/summary/', get_risk_summary, name='risk_summary'),
    path('risk/', get_risk_summary, name='risk_summary_alias'),
    path('routes/calculate/', calculate_route, name='calculate_route'),
    path('routes/navigate/', calculate_route, name='navigate_route'),
    path('telemetry/summary/', get_telemetry_summary, name='telemetry_summary'),
]
