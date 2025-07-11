from rest_framework import serializers
from .models import TransferTracking, TransferTicket

class TransferTrackingSerializer(serializers.ModelSerializer):
    class Meta:
        model = TransferTracking
        fields = '__all__'

class TransferTicketSerializer(serializers.ModelSerializer):
    class Meta:
        model = TransferTicket
        fields = '__all__'

class TransferTicketListItemSerializer(serializers.ModelSerializer):
    performance_id = serializers.SerializerMethodField()
    performance_main_image = serializers.SerializerMethodField()
    performance_title = serializers.SerializerMethodField()
    performer_name = serializers.SerializerMethodField()
    session_datetime = serializers.SerializerMethodField()
    venue_name = serializers.SerializerMethodField()
    seat_number = serializers.SerializerMethodField()
    seat_price = serializers.SerializerMethodField()
    
    class Meta:
        model = TransferTicket
        fields = [
            'transfer_ticket_id',
            'performance_id',
            'performance_main_image', # 공연 포스터/썸네일
            'performance_title', # 공연 이름
            'performer_name', # 공연자명
            'session_datetime', # 공연 일시
            'venue_name', # 장소
            'seat_number', # 좌석 정보
            'seat_price', # 가격
            'created_datetime', # 양도 등록 일시
        ]
    
    def get_performance_id(self, obj):
        performance = obj.nft_ticket.performance_session.performance
        return performance
        
    def get_performance_main_image(self, obj):
        performance = obj.nft_ticket.performance_session.performance
        return performance.main_image if performance.main_image else None
    
    def get_performance_title(self, obj):
        performance = obj.nft_ticket.performance_session.performance
        return performance.title

    def get_performer_name(self, obj):
        performance = obj.nft_ticket.performance_session.performance
        return performance.performer.performer_name if performance.performer else None

    def get_session_datetime(self, obj):
        session = obj.nft_ticket.performance_session
        return session.session_datetime
        
    def get_venue_name(self, obj):
        performance = obj.nft_ticket.performance_session.performance
        return performance.venue_name
        
    def get_seat_number(self, obj):
        seat = obj.nft_ticket.seat
        return seat.seat_number
        
    def get_seat_price(self, obj):
        seat = obj.nft_ticket.seat
        return seat.seat_pricing.price