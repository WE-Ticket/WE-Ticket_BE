from rest_framework import serializers
from .models import TransferTracking, TransferTicket, TransferTicketUniqueCode
from ticket.models import Ticket
from datetime import timedelta
from django.utils import timezone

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
    seat_zone = serializers.SerializerMethodField()
    seat_grade = serializers.SerializerMethodField()
    
    class Meta:
        model = TransferTicket
        fields = [
            'transfer_ticket_id',
            'performance_id',
            'performance_main_image', # 공연 포스터/썸네일
            'performance_title', # 공연 이름
            'performer_name', # 공연자 이름
            'session_datetime', # 공연 일시
            'venue_name', # 공연장 이름
            'seat_number', # 좌석 정보 (열, 번호)
            'seat_zone', # 좌석 정보 (구역)
            'seat_grade', # 좌석 등급
            'transfer_ticket_price', # 양도 가격
            'created_datetime', # 양도 등록 일시
        ]
    
    def get_performance_id(self, obj):
        performance = obj.nft_ticket.performance_session.performance
        return performance.performance_id
        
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
    
    def get_seat_zone(self, obj):
        seat = obj.nft_ticket.seat
        return seat.seat_zone

    def get_seat_grade(self, obj):
        seat = obj.nft_ticket.seat
        return seat.seat_pricing.seat_grade
    
class TransferTicketDetailSerializer(serializers.ModelSerializer):
    performance_id = serializers.SerializerMethodField()
    performance_main_image = serializers.SerializerMethodField()
    performance_title = serializers.SerializerMethodField()
    performer_name = serializers.SerializerMethodField()
    session_datetime = serializers.SerializerMethodField()
    venue_name = serializers.SerializerMethodField()
    venue_location = serializers.SerializerMethodField()
    seat_number = serializers.SerializerMethodField()
    seat_zone = serializers.SerializerMethodField()
    seat_grade = serializers.SerializerMethodField()
    seat_price = serializers.SerializerMethodField()
    transfer_buyer_fee = serializers.SerializerMethodField()
    total_price = serializers.SerializerMethodField()
    
    class Meta:
        model = TransferTicket
        fields = [
            'transfer_ticket_id',
            'performance_id',
            'performance_main_image', # 공연 포스터/썸네일
            'performance_title', # 공연 이름
            'performer_name', # 공연자 이름
            'session_datetime', # 공연 일시
            'venue_name', # 공연장 이름
            'venue_location', # 공연장 위치
            'seat_number', # 좌석 정보 (열, 번호)
            'seat_zone', # 좌석 정보 (구역)
            'seat_grade', # 좌석 등급
            'seat_price', # 원래 가격
            'transfer_ticket_price', # 양도 가격
            'transfer_buyer_fee', # 양도티켓 구매자 수수료
            'total_price', # 최종 가격 (양도 가격 + 구매자 수수료)
            'created_datetime', # 양도 등록 일시
        ]
    
    def get_performance_id(self, obj):
        performance = obj.nft_ticket.performance_session.performance
        return performance.performance_id
        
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
    
    def get_venue_location(self, obj):
        performance = obj.nft_ticket.performance_session.performance
        return performance.venue_location
        
    def get_seat_number(self, obj):
        seat = obj.nft_ticket.seat
        return seat.seat_number

    def get_seat_zone(self, obj):
        seat = obj.nft_ticket.seat
        return seat.seat_zone
    
    def get_seat_grade(self, obj):
        seat = obj.nft_ticket.seat
        return seat.seat_pricing.seat_grade
        
    def get_seat_price(self, obj):
        seat = obj.nft_ticket.seat
        return seat.seat_pricing.price

    def get_transfer_buyer_fee(self, obj):
        return int(obj.transfer_ticket_price * 0.1) # 양도 구매자 수수료 10%
    
    def get_total_price(self, obj):
        return int(obj.transfer_ticket_price * 1.1) # 양도 구매자 수수료 10%
    
class TransferTicketUniqueCodeSerializer(serializers.ModelSerializer):
    expiry_datetime = serializers.SerializerMethodField()
    
    class Meta:
        model = TransferTicketUniqueCode
        fields = [
            'transfer_ticket',
            'temp_unique_code',
            'created_datetime',
            'expiry_datetime',
        ]
        
    def get_expiry_datetime(self, obj):
        return obj.created_datetime + timedelta(hours=24)

class MyRegisteredTransferTicketSerializer(serializers.ModelSerializer):
    performance_id = serializers.SerializerMethodField()
    performance_main_image = serializers.SerializerMethodField()
    performance_title = serializers.SerializerMethodField()
    performer_name = serializers.SerializerMethodField()
    session_datetime = serializers.SerializerMethodField()
    venue_name = serializers.SerializerMethodField()
    venue_location = serializers.SerializerMethodField()
    seat_number = serializers.SerializerMethodField()
    seat_zone = serializers.SerializerMethodField()
    seat_grade = serializers.SerializerMethodField()
    seat_price = serializers.SerializerMethodField()
    transfer_seller_fee = serializers.SerializerMethodField()
    
    class Meta:
        model = TransferTicket
        fields = [
            'transfer_ticket_id',
            'performance_id',
            'performance_main_image', # 공연 포스터/썸네일
            'performance_title', # 공연 이름
            'performer_name', # 공연자 이름
            'session_datetime', # 공연 일시
            'venue_name', # 공연장 이름
            'venue_location', # 공연장 위치
            'seat_number', # 좌석 정보 (열, 번호)
            'seat_zone', # 좌석 정보 (구역)
            'seat_grade', # 좌석 등급
            'seat_price', # 원래 가격
            'transfer_ticket_price', # 양도 가격
            'transfer_seller_fee', # 양도티켓 판매자 수수료
            'created_datetime', # 양도 등록 일시,
            'is_public_transfer',
            'transfer_status',
            'finished_datetime', # 판매 완료 일시
        ]
    
    def get_performance_id(self, obj):
        performance = obj.nft_ticket.performance_session.performance
        return performance.performance_id
        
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
    
    def get_venue_location(self, obj):
        performance = obj.nft_ticket.performance_session.performance
        return performance.venue_location
        
    def get_seat_number(self, obj):
        seat = obj.nft_ticket.seat
        return seat.seat_number

    def get_seat_zone(self, obj):
        seat = obj.nft_ticket.seat
        return seat.seat_zone
    
    def get_seat_grade(self, obj):
        seat = obj.nft_ticket.seat
        return seat.seat_pricing.seat_grade
        
    def get_seat_price(self, obj):
        seat = obj.nft_ticket.seat
        return seat.seat_pricing.price

    def get_transfer_seller_fee(self, obj):
        return int(obj.transfer_ticket_price * 0.1) # 양도 판매자 수수료 10%

class MyTransferableTicketSerializer(serializers.ModelSerializer):
    performance_id = serializers.SerializerMethodField()
    performance_main_image = serializers.SerializerMethodField()
    performance_title = serializers.SerializerMethodField()
    performer_name = serializers.SerializerMethodField()
    session_datetime = serializers.SerializerMethodField()
    venue_name = serializers.SerializerMethodField()
    venue_location = serializers.SerializerMethodField()
    seat_number = serializers.SerializerMethodField()
    seat_zone = serializers.SerializerMethodField()
    seat_grade = serializers.SerializerMethodField()
    seat_price = serializers.SerializerMethodField()
    
    is_registerable = serializers.SerializerMethodField()
    
    class Meta:
        model = Ticket
        fields = [
            'ticket_id',
            
            'performance_id',
            'performance_main_image', # 공연 포스터/썸네일
            'performance_title', # 공연 이름
            'performer_name', # 공연자 이름
            'session_datetime', # 공연 일시
            'venue_name', # 공연장 이름
            'venue_location', # 공연장 위치
            'seat_number', # 좌석 정보 (열, 번호)
            'seat_zone', # 좌석 정보 (구역)
            'seat_grade', # 좌석 등급
            'seat_price', # 원래 가격
            
            'is_registerable', # 공연 7일 전까지만 등록 가능
        ]
    
    def get_performance_id(self, obj):
        performance = obj.performance_session.performance
        return performance.performance_id
        
    def get_performance_main_image(self, obj):
        performance = obj.performance_session.performance
        return performance.main_image if performance.main_image else None
    
    def get_performance_title(self, obj):
        performance = obj.performance_session.performance
        return performance.title

    def get_performer_name(self, obj):
        performance = obj.performance_session.performance
        return performance.performer.performer_name if performance.performer else None

    def get_session_datetime(self, obj):
        session = obj.performance_session
        return session.session_datetime
        
    def get_venue_name(self, obj):
        performance = obj.performance_session.performance
        return performance.venue_name
    
    def get_venue_location(self, obj):
        performance = obj.performance_session.performance
        return performance.venue_location
        
    def get_seat_number(self, obj):
        seat = obj.seat
        return seat.seat_number

    def get_seat_zone(self, obj):
        seat = obj.seat
        return seat.seat_zone
    
    def get_seat_grade(self, obj):
        seat = obj.seat
        return seat.seat_pricing.seat_grade
        
    def get_seat_price(self, obj):
        seat = obj.seat
        return seat.seat_pricing.price
    
    def get_is_registerable(self, obj):
        session_datetime = obj.performance_session.session_datetime
        return (session_datetime - timedelta(days=7) > timezone.now()) # 공연 7일 전까지만 등록 가능

class TransferTicketRegisterSerializer(serializers.ModelSerializer):
    class Meta:
        model = TransferTicket
        fields = [
            "transfer_ticket_id",
            "transfer_status",
            "is_public_transfer",
            "transfer_ticket_price",
        ]

class TransferTicketProcessSerializer(serializers.ModelSerializer):
    class Meta:
        model = TransferTicket
        fields = [
            'transfer_ticket_id',
            'transfer_ticket_price',
            'buyer_payment',
            'seller_refund',
            'finished_datetime',
            'transfer_status',
            'transaction_hash'
        ]