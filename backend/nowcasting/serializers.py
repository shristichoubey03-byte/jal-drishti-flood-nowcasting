from rest_framework import serializers
from .models import (
    City, PilotArea, DrainageSegment, RoadSegment,
    HistoricalFloodEvent, CitizenReport, IMDWeatherStation,
    WeatherObservation, DEMMetadata, HotspotMarker,
    Landmark, CitizenComplaint
)
from .citizen_service import CitizenService

class CitySerializer(serializers.ModelSerializer):
    pilot_areas_count = serializers.IntegerField(source='pilot_areas.count', read_only=True)

    class Meta:
        model = City
        fields = '__all__'


class PilotAreaSerializer(serializers.ModelSerializer):
    city_name = serializers.CharField(source='city.name', read_only=True)
    roads_count = serializers.IntegerField(source='roads.count', read_only=True)
    drains_count = serializers.IntegerField(source='drains.count', read_only=True)

    class Meta:
        model = PilotArea
        fields = '__all__'


class DrainageSegmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = DrainageSegment
        fields = '__all__'


class RoadSegmentSerializer(serializers.ModelSerializer):
    drain_name = serializers.CharField(source='drainage_connection.name', read_only=True, default='')

    class Meta:
        model = RoadSegment
        fields = '__all__'


class HistoricalFloodEventSerializer(serializers.ModelSerializer):
    road_name = serializers.CharField(source='road_segment.name', read_only=True, default='')

    class Meta:
        model = HistoricalFloodEvent
        fields = '__all__'


class CitizenReportSerializer(serializers.ModelSerializer):
    road_name = serializers.CharField(source='road_segment.name', read_only=True, default='')

    class Meta:
        model = CitizenReport
        fields = '__all__'
        read_only_fields = ['report_id', 'timestamp', 'flood_related', 'confidence_score', 'road_segment']

    def create(self, validated_data):
        description = validated_data.get('description', '')
        lat = validated_data.get('latitude')
        lon = validated_data.get('longitude')

        # Run NLP analysis
        nlp_result = CitizenService.analyze_report_text(description)
        validated_data['flood_related'] = nlp_result['flood_related']
        validated_data['confidence_score'] = nlp_result['confidence']
        if 'severity' not in validated_data or not validated_data['severity']:
            validated_data['severity'] = nlp_result['severity']

        # Find nearest road segment
        candidate_roads = list(RoadSegment.objects.all())
        nearest_road, dist_m = CitizenService.find_nearest_road(lat, lon, candidate_roads)
        if nearest_road and dist_m < 500.0:  # Within 500m
            validated_data['road_segment'] = nearest_road

        return super().create(validated_data)


class IMDWeatherStationSerializer(serializers.ModelSerializer):
    city_name = serializers.CharField(source='city.name', read_only=True)

    class Meta:
        model = IMDWeatherStation
        fields = '__all__'


class WeatherObservationSerializer(serializers.ModelSerializer):
    pilot_area_name = serializers.CharField(source='pilot_area.name', read_only=True)

    class Meta:
        model = WeatherObservation
        fields = '__all__'


class DEMMetadataSerializer(serializers.ModelSerializer):
    pilot_area_name = serializers.CharField(source='pilot_area.name', read_only=True)

    class Meta:
        model = DEMMetadata
        fields = '__all__'


class HotspotMarkerSerializer(serializers.ModelSerializer):
    class Meta:
        model = HotspotMarker
        fields = '__all__'


class LandmarkSerializer(serializers.ModelSerializer):
    class Meta:
        model = Landmark
        fields = '__all__'


class CitizenComplaintSerializer(serializers.ModelSerializer):
    class Meta:
        model = CitizenComplaint
        fields = '__all__'
