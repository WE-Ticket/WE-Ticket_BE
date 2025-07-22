from rest_framework import serializers
from performance.models import Performance, PerformanceSession, SeatPricing, Seat
from ticket.models import *
from user.models import User
from django.utils.timezone import localtime
from django.utils.dateparse import parse_datetime
from transfer.models import TransferTicket
from django.shortcuts import get_object_or_404
from django.utils import timezone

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

    def to_representation(self, instance):
        data = super().to_representation(instance)

        # instance가 dict일 때 session_datetime 얻기
        dt = None
        if isinstance(instance, dict):
            dt = instance.get('session_datetime')
        else:
            dt = getattr(instance, 'session_datetime', None)

        if dt:
            # dt가 문자열이면 datetime 객체로 변환
            if isinstance(dt, str):
                dt = parse_datetime(dt)
            # timezone 변환 및 tzinfo 제거
            dt = dt.astimezone().replace(tzinfo=None)
            data['session_datetime'] = dt.isoformat(sep=' ', timespec='seconds')
        else:
            data['session_datetime'] = None

        return data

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
    session_datetime = serializers.SerializerMethodField()
    is_available = serializers.SerializerMethodField()

    class Meta:
        model = PerformanceSession
        fields = ['performance_session_id', 'session_datetime', 'remaining_seats', 'is_available']

    def get_remaining_seats(self, obj):
        total_seats = Seat.objects.filter(seat_pricing__performance=obj.performance, performance_session=obj).count()
        reserved_seats = Ticket.objects.filter(performance_session=obj).count()
        return total_seats - reserved_seats
    
    def get_session_datetime(self, obj):
        dt = localtime(obj.session_datetime).replace(tzinfo=None)
        return dt.isoformat(sep=' ', timespec='seconds')
    
    def get_is_available(self, obj):
        now = timezone.now()
        if obj.session_datetime < now:
            return False
        return Seat.objects.filter(
            performance_session=obj,
            reservation_status='available'
        ).exists()

class TicketCreateSerializer(serializers.Serializer):
    performance_session_id = serializers.IntegerField()
    seat_id = serializers.IntegerField()
    user_id = serializers.IntegerField()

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

        if Ticket.objects.filter(performance_session=data['performance_session'], seat=seat, is_disabled=False).exists():
            raise serializers.ValidationError("This seat is already reserved.")

        try:
            data['user'] = User.objects.get(pk=data['user_id'])
        except User.DoesNotExist:
            raise serializers.ValidationError("Invalid user_id.")

        return data

    def to_blockchain_args(self):
        user = self.validated_data['user']
        seat = self.validated_data['seat']
        session = self.validated_data['performance_session']

        did = user.did
        performance_id = session.performance.performance_id
        session_id = session.performance_session_id
        seat_number = seat.seat_number
        price = seat.seat_pricing.price
        datetime_str = localtime(session.session_datetime).replace(tzinfo=None).isoformat(timespec='seconds').replace('T', ' ')

        auth_level = str(user.identity_verification_method)
        public_key = "TEMP_PUBLIC_KEY"  # 임시 값
        auth_timestamp = user.last_verification_datetime.isoformat() if user.last_verification_datetime else ""

        return (
            did,
            performance_id,
            session_id,
            seat_number,
            price,
            datetime_str,
            auth_level,
            public_key,
            auth_timestamp
        )
    
class TicketSerializer(serializers.ModelSerializer):
    class Meta:
        model = Ticket
        fields = '__all__'

class TicketDetailSerializer(serializers.ModelSerializer):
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
    
    transfer_history = serializers.SerializerMethodField()
    
    class Meta:
        model = Ticket
        fields = [
            'ticket_id', #XXX: 티켓 고유번호가 이게 맞아? (nft token id)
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
            'ticket_status',
            'created_at', # 티켓 발행 일시 #XXX: 양도 이행 구현 후 created_at 필드가 발행일시 의미하는 게 맞는지 점검
            'transfer_history', # 소유권 이력 #TODO: 블록체인에 기록된 거 불러오기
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

    def get_transfer_history(self, obj):
        return [] #TODO: 블록체인에 기록된 소유권 이력 불러오기 (혹은 DB에 저장된 내역 역추적?)

class OwnedTicketListSerializer(serializers.ModelSerializer):
    performance_id = serializers.SerializerMethodField()
    performance_main_image = serializers.SerializerMethodField()
    performance_title = serializers.SerializerMethodField()
    performer_name = serializers.SerializerMethodField()
    session_datetime = serializers.SerializerMethodField()
    venue_name = serializers.SerializerMethodField()
    seat_number = serializers.SerializerMethodField()
    seat_zone = serializers.SerializerMethodField()
    seat_grade = serializers.SerializerMethodField()
    
    transfer_ticket_id = serializers.SerializerMethodField()
    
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
            'seat_number', # 좌석 정보 (열, 번호)
            'seat_zone', # 좌석 정보 (구역)
            'seat_grade', # 좌석 등급
            'ticket_status', # 상태 (입장 예정 / 양도 중 / 사용 완료 / 만료)
            'complete_datetime', # (사용 완료면) 입장 시각
            'transfer_ticket_id', # (양도 중이면) 양도 티켓 id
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
    
    def get_seat_number(self, obj):
        seat = obj.seat
        return seat.seat_number
    
    def get_seat_zone(self, obj):
        seat = obj.seat
        return seat.seat_zone
            
    def get_seat_grade(self, obj):
        seat = obj.seat
        return seat.seat_pricing.seat_grade
    
    def get_transfer_ticket_id(self, obj):
        return obj.transfer_ticket_id

class PaymentHistorySerializer(serializers.ModelSerializer):
    performance_id = serializers.SerializerMethodField()
    performance_main_image = serializers.SerializerMethodField()
    performance_title = serializers.SerializerMethodField()
    performer_name = serializers.SerializerMethodField()
    session_datetime = serializers.SerializerMethodField()
    venue_name = serializers.SerializerMethodField()
    seat_number = serializers.SerializerMethodField()
    
    ticket_id = serializers.SerializerMethodField()
    transfer_ticket_id = serializers.SerializerMethodField()
    
    # 결제정보: 공통
    payment_number = serializers.SerializerMethodField()
    price = serializers.SerializerMethodField()
    mothod = serializers.SerializerMethodField()
    payment_datetime = serializers.SerializerMethodField()

    # 결제정보: 입금 대기
    deposit_account = serializers.SerializerMethodField()
    deposit_deadline = serializers.SerializerMethodField()

    # 결제정보: 양도 완료
    transfer_finished_datetime = serializers.SerializerMethodField()

    # 결제정보: 환불
    cancel_request_datetime = serializers.SerializerMethodField()
    cancel_request_reason = serializers.SerializerMethodField()
    refund_finish_datetime = serializers.SerializerMethodField()
    
    class Meta:
        model = Payment
        fields = [
            'payment_id',
            'type',
            'status',
            'created_at',
            
            'ticket_id',
            'transfer_ticket_id', # (양도 구매/판매면) 양도 티켓 id
            
            'performance_id',
            'performance_main_image', # 공연 포스터/썸네일
            'performance_title', # 공연 이름
            'performer_name', # 공연자 이름
            'session_datetime', # 공연 일시
            'venue_name', # 공연장 이름
            'seat_number', # 좌석 정보 (구역, 열, 번호)
            
            # 결제정보: 공통
            "payment_number",
            "price",
            "mothod",
            "payment_datetime",
            
            # 결제정보: 입금 대기
            "deposit_account",
            "deposit_deadline",
            
            # 결제정보: 양도 완료
            "transfer_finished_datetime",
            
            # 결제정보: 환불
            "cancel_request_datetime",
            "cancel_request_reason",
            "refund_finish_datetime",
        ]
    
    def get_ticket_id(self, obj):
        ticket = obj.ticket.all() # Payment -> Ticket 역참조
        return ticket.first().ticket_id if ticket.exists() else None 

    def get_transfer_ticket_id(self, obj):
        transfer_ticket = obj.seller_transferticket.all() # Payment -> TransferTicket 역참조
        if not transfer_ticket.exists():
            transfer_ticket = obj.buyer_transferticket.all() # Payment -> TransferTicket 역참조
        return transfer_ticket.first().transfer_ticket_id if transfer_ticket.exists() else None
    
    def get_performance_id(self, obj):
        nft_ticket = get_object_or_404(Ticket, ticket_id=self.get_ticket_id(obj))
        performance = nft_ticket.performance_session.performance
        return performance.performance_id
        
    def get_performance_main_image(self, obj):
        nft_ticket = get_object_or_404(Ticket, ticket_id=self.get_ticket_id(obj))
        performance = nft_ticket.performance_session.performance
        return performance.main_image if performance.main_image else None
    
    def get_performance_title(self, obj):
        nft_ticket = get_object_or_404(Ticket, ticket_id=self.get_ticket_id(obj))
        performance = nft_ticket.performance_session.performance
        return performance.title

    def get_performer_name(self, obj):
        nft_ticket = get_object_or_404(Ticket, ticket_id=self.get_ticket_id(obj))
        performance = nft_ticket.performance_session.performance
        return performance.performer.performer_name if performance.performer else None

    def get_session_datetime(self, obj):
        nft_ticket = get_object_or_404(Ticket, ticket_id=self.get_ticket_id(obj))
        session = nft_ticket.performance_session
        return session.session_datetime
        
    def get_venue_name(self, obj):
        nft_ticket = get_object_or_404(Ticket, ticket_id=self.get_ticket_id(obj))
        performance = nft_ticket.performance_session.performance
        return performance.venue_name
    
    def get_seat_number(self, obj):
        nft_ticket = get_object_or_404(Ticket, ticket_id=self.get_ticket_id(obj))
        seat = nft_ticket.seat
        return seat.seat_number
    
    # FIXME: 결제정보 하드코딩. PG사 연결 후 수정
    # 결제정보: 공통
    def get_payment_number(self, obj):
        return 'ORD202506201430001'
    def get_price(self, obj):
        return 130000
    def get_mothod(self, obj):
        return '카카오페이'
    def get_payment_datetime(self, obj):
        return '2025-07-01 10:30:00'
    
    # 결제정보: 입금 대기
    def get_deposit_account(self, obj):
        return "신한 100-123-123456" if obj.type == 'buy_ticket' and obj.status == 'in_progress' else None
    def get_deposit_deadline(self, obj):
        return "2025-07-02 00:00:00" if obj.type == 'buy_ticket' and obj.status == 'in_progress' else None
    
    # 결제정보: 양도 완료
    def get_transfer_finished_datetime(self, obj):
        transfer_ticket_id=self.get_transfer_ticket_id(obj)
        if transfer_ticket_id:
            transfer_ticket = get_object_or_404(TransferTicket, transfer_ticket_id=transfer_ticket_id)
            return transfer_ticket.finished_datetime
        else:
            return None
    
    # 결제정보: 환불
    def get_cancel_request_datetime(self, obj):
        nft_ticket = get_object_or_404(Ticket, ticket_id=self.get_ticket_id(obj))
        return nft_ticket.cancel_request_datetime
    def get_cancel_request_reason(self, obj):
        nft_ticket = get_object_or_404(Ticket, ticket_id=self.get_ticket_id(obj))
        return nft_ticket.cancel_request_reason
    
    def get_refund_finish_datetime(self, obj):
        return "2025-07-02 00:00:00" if obj.type in ['cancel_ticket', 'sell_transfer_ticket'] and obj.status == 'completed' else None

################## 입장 API 추가 ################## 
class VerifyEntryByNFCSerializer(serializers.Serializer):
    user_id = serializers.IntegerField(required=True)
    ticket_id = serializers.CharField(required=True)

class ManualVerifyInfoRequestSerializer(serializers.Serializer):
    user_id = serializers.IntegerField()
    ticket_id = serializers.CharField()

class ManualVerifyInfoResponseSerializer(serializers.Serializer):
    full_name = serializers.CharField()
    birth_date = serializers.DateField()
    sex = serializers.CharField()
    phone_number = serializers.CharField()
    verification_level = serializers.CharField()

class ManualVerifyCheckRequestSerializer(serializers.Serializer):
    user_id = serializers.IntegerField()
    ticket_id = serializers.CharField()
    validator_auth_code = serializers.CharField()

class ManualVerifyCheckResponseSerializer(serializers.Serializer):
    success = serializers.BooleanField()

################################################## 