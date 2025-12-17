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
    performer_name = serializers.SerializerMethodField()
    class Meta:
        model = Performance
        fields = [
            'performance_id',
            'main_image',
            'title',
            'start_date',
            'end_date',
            'venue_name',
            'performer_id',
            'performer_name'
        ]

    def get_performer_name(self, obj):
        return obj.performer.performer_name if obj.performer else None


class PerformanceListItemSerializer(serializers.ModelSerializer):
    min_price = serializers.SerializerMethodField()
    performer_name = serializers.SerializerMethodField()
    is_ticket_open = serializers.SerializerMethodField()
    is_sold_out = serializers.SerializerMethodField()
    ticket_open_datetime = serializers.DateTimeField(format="%Y-%m-%d %H:%M:%S")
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
            'is_ticket_open',
            'is_sold_out',
            'ticket_open_datetime',
        ]

    def get_min_price(self, obj):
        min_price = SeatPricing.objects.filter(performance=obj).order_by('price').first()
        return min_price.price if min_price else None

    def get_performer_name(self, obj):
        return obj.performer.performer_name if obj.performer else None

    def get_is_ticket_open(self, obj):
        return obj.is_ticket_open

    def get_is_sold_out(self, obj):
        return obj.is_sold_out()

class PerformanceDetailSerializer(serializers.ModelSerializer):
    min_price = serializers.SerializerMethodField()
    performer_name = serializers.SerializerMethodField()
    is_ticket_open = serializers.SerializerMethodField()
    is_sold_out = serializers.SerializerMethodField()
    sessions = serializers.SerializerMethodField()
    ticket_open_datetime = serializers.DateTimeField(format="%Y-%m-%d %H:%M:%S")

    class Meta:
        model = Performance
        fields = [
            'performance_id',
            'main_image',
            'is_hot',
            'title',
            'performer_name',
            'start_date',
            'end_date',
            'venue_name',
            'venue_location',
            'min_price',
            'age_rating',
            'genre',
            'tags',
            'detail_images',
            'is_ticket_open',
            'is_sold_out',
            'ticket_open_datetime',
            'sessions',
        ]

    def get_min_price(self, obj):
        min_price = SeatPricing.objects.filter(performance=obj).order_by('price').first()
        return min_price.price if min_price else None
    
    def get_performer_name(self, obj):
        return obj.performer.performer_name if obj.performer else None
    
    def get_is_ticket_open(self, obj):
        now = timezone.now()
        return obj.ticket_open_datetime <= now

    def get_is_sold_out(self, obj):
        return not Seat.objects.filter(
            seat_pricing__performance=obj,
            reservation_status='available'
        ).exists()
    
    def get_sessions(self, obj):
        from django.utils.timezone import localtime
        sessions = PerformanceSession.objects.filter(performance=obj).order_by('session_datetime')
        return [
            localtime(session.session_datetime).replace(tzinfo=None).isoformat(timespec='seconds').replace('T', ' ')
            for session in sessions
        ]