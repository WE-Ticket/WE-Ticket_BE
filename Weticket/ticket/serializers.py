from rest_framework import serializers
from performance.models import Performance, PerformanceSession, SeatPricing, Seat
from ticket.models import Ticket
from user.models import User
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

class TicketCreateSerializer(serializers.Serializer):
    performance_session_id = serializers.IntegerField()
    seat_id = serializers.IntegerField()
    user_id = serializers.IntegerField()
    payment_info = serializers.JSONField(required=False)

    def validate(self, data):
        try:
            data['performance_session'] = PerformanceSession.objects.get(pk=data['performance_session_id'])
        except PerformanceSession.DoesNotExist:
            raise serializers.ValidationError("Invalid performance_session_id.")

        try:
            seat = Seat.objects.get(pk=data['seat_id'], performance_session_id=data['performance_session_id'])
            data['seat'] = seat
        except Seat.DoesNotExist:
            raise serializers.ValidationError("Invalid seat_id for this session.")

        if Ticket.objects.filter(performance_session=data['performance_session'], seat=seat).exists():
            raise serializers.ValidationError("This seat is already reserved.")

        try:
            data['user'] = User.objects.get(pk=data['user_id'])
        except User.DoesNotExist:
            raise serializers.ValidationError("Invalid user_id.")

        return data

    def create(self, validated_data):
        from uuid import uuid4

        nft_ticket_id = str(uuid4())

        ticket = Ticket.objects.create(
            nft_ticket_id=nft_ticket_id,
            user=validated_data['user'],
            performance_session=validated_data['performance_session'],
            seat=validated_data['seat'],
            payment_info=validated_data.get('payment_info', {})
        )

        return ticket

class TicketSerializer(serializers.ModelSerializer):
    class Meta:
        model = Ticket
        fields = '__all__'
