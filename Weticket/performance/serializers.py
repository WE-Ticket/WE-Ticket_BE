from rest_framework import serializers
from .models import *
from django.utils import timezone


class PerformanceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Performance
        fields = '__all__'
class HotPerformanceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Performance
        fields = [
            'performance_id',
            'title',
            'main_image',
            'start_date',
            'end_date',
            'venue_name',
            'is_hot',
        ]

class AvailablePerformanceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Performance
        fields = [
            'performance_id',
            'main_image'
            'title',
            'start_date',
            'end_date',
            'venue_name',
        ]

class PerformanceListItemSerializer(serializers.ModelSerializer):
    min_price = serializers.SerializerMethodField()
    performer_name = serializers.SerializerMethodField()
    class Meta:
        model = Performance
        fields = [
            'performance_id',
            'genre',
            'main_image',
            'title',
            'performer_name',
            'venue_name',
            'start_date',
            'end_date',
            'min_price',
            'is_hot',
            'tags',
        ]

    def get_min_price(self, obj):
        min_price = SeatPricing.objects.filter(performance=obj).order_by('price').first()
        return min_price.price if min_price else None

    def get_performer_name(self, obj):
        return obj.performer.performer_name if obj.performer else None

class PerformanceDetailSerializer(serializers.ModelSerializer):
    min_price = serializers.SerializerMethodField()
    performer_name = serializers.SerializerMethodField()

    class Meta:
        model = Performance
        fields = [
            'performance_id',
            'main_image',
            'is_available',
            'is_hot',
            'title',
            'performer_name',
            'start_date',
            'end_date',
            'venue_name',
            'min_price',
            'genre',
            'tags',
            'detail_image',
        ]

    def get_min_price(self, obj):
        min_price = SeatPricing.objects.filter(performance=obj).order_by('price').first()
        return min_price.price if min_price else None
    
    def get_performer_name(self, obj):
        return obj.performer.performer_name if obj.performer else None