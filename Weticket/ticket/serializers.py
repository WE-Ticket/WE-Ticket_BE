from rest_framework import serializers
from performance.models import Performance, PerformanceSession, SeatPricing, Seat
from ticket.models import Ticket

class SeatSerializer(serializers.ModelSerializer):
    class Meta:
        model = Seat
        fields = ['seat_id', 'seat_number', 'reservation_status']

class SeatZoneSerializer(serializers.Serializer):
    seat_zone = serializers.CharField()
    seat_grade = serializers.CharField()
    price = serializers.IntegerField()
    remaining_seats = serializers.IntegerField()

class PerformanceSeatDetailSerializer(serializers.Serializer):
    performance_id = serializers.IntegerField()
    title = serializers.CharField()
    performer_name = serializers.CharField(allow_null=True)
    venue_name = serializers.CharField()
    session_datetime = serializers.DateTimeField()
    seat_pricing_info = SeatZoneSerializer(many=True)

class SeatPricingSimpleSerializer(serializers.ModelSerializer):
    class Meta:
        model = SeatPricing
        fields = ['seat_grade', 'price']

class PerformanceScheduleSerializer(serializers.ModelSerializer):
    performer_name = serializers.SerializerMethodField()
    sessions = serializers.SerializerMethodField()
    seat_pricings = serializers.SerializerMethodField()

    class Meta:
        model = Performance
        fields = ['performance_id', 'title', 'performer_name', 'venue_name', 'seat_pricings', 'sessions']

    def get_performer_name(self, obj):
        return obj.performer.performer_name if obj.performer else None

    def get_sessions(self, obj):
        sessions = PerformanceSession.objects.filter(performance=obj).order_by('session_datetime')
        return PerformanceSessionSerializer(sessions, many=True).data

    def get_seat_pricings(self, obj):
        seat_pricings = SeatPricing.objects.filter(performance=obj)
        return SeatPricingSimpleSerializer(seat_pricings, many=True).data

class PerformanceSessionSerializer(serializers.ModelSerializer):
    remaining_seats = serializers.SerializerMethodField()

    class Meta:
        model = PerformanceSession
        fields = ['performance_session_id', 'session_datetime', 'remaining_seats']

    def get_remaining_seats(self, obj):
        total_seats = Seat.objects.filter(seat_pricing__performance=obj.performance, performance_session=obj).count()
        reserved_seats = Ticket.objects.filter(performance_session=obj).count()
        return total_seats - reserved_seats

class TicketSerializer(serializers.ModelSerializer):
    class Meta:
        model = Ticket
        fields = '__all__'
