from rest_framework import serializers
from performance.models import Performance, PerformanceSession, SeatPricing, Seat
from ticket.models import *
from user.models import User
from django.utils.timezone import localtime
from django.utils.dateparse import parse_datetime
from transfer.models import TransferTicket
from django.shortcuts import get_object_or_404
from django.utils import timezone
from .blockchain_service import get_ticket_info_by_token_id
from datetime import datetime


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
        total_seats = Seat.objects.filter(seat_pricing__performance=obj.performance, performance_session=obj)
        reserved_seats = total_seats.exclude(reservation_status='available')
        return total_seats.count() - reserved_seats.count()
    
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
    payment_number = serializers.CharField()

    def validate(self, data):
        # 티켓 발행 관련
        try:
            data['performance_session'] = PerformanceSession.objects.get(pk=data['performance_session_id'])
        except PerformanceSession.DoesNotExist:
            raise serializers.ValidationError("Invalid performance_session_id.")

        try:
            seat = Seat.objects.get(pk=data['seat_id'], performance_session_id=data['performance_session_id'])
            data['seat'] = seat
        except Seat.DoesNotExist:
            raise serializers.ValidationError("Invalid seat_id for this session.")

        if seat.reservation_status != 'available':
            raise serializers.ValidationError("This seat is already reserved.")

        try:
            data['user'] = User.objects.get(pk=data['user_id'])
        except User.DoesNotExist:
            raise serializers.ValidationError("Invalid user_id.")
        
        if TicketOwnership.objects.filter(user=data['user'], ticket__performance_session=data['performance_session_id']).exists():
            raise serializers.ValidationError("1인 1티켓만 가능")

        # 결제 검증
        if not data['payment_number']:
            raise serializers.ValidationError("No payment_number value")
        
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

class TicketPaymentTargetSerializer(serializers.Serializer):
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

        if seat.reservation_status != 'available':
            raise serializers.ValidationError("This seat is already reserved.")

        try:
            data['user'] = User.objects.get(pk=data['user_id'])
        except User.DoesNotExist:
            raise serializers.ValidationError("Invalid user_id.")
        
        if TicketOwnership.objects.filter(user=data['user'], ticket__performance_session=data['performance_session_id']).exists():
            raise serializers.ValidationError("1인 1티켓만 가능")

        return data
    
class TicketSerializer(serializers.ModelSerializer):
    class Meta:
        model = Ticket
        fields = '__all__'

class AbstractTicketInfoSerializer(serializers.ModelSerializer):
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
        fields = [
            'performance_id',
            'performance_main_image', # 공연 포스터/썸네일
            'performance_title', # 공연 이름
            'performer_name', # 공연자 이름
            'session_datetime', # 공연 일시
            'venue_name', # 공연장 이름
            'seat_number', # 좌석 정보 (열, 번호)
            'seat_zone', # 좌석 정보 (구역)
            'seat_grade', # 좌석 등급
        ]
        abstract = True
    
    def to_representation(self, instance): # 관련 객체들을 미리 조회해서 캐시
        self._ticket = instance.ticket
        self._performance = self._ticket.performance_session.performance
        self._session = self._ticket.performance_session
        self._seat = self._ticket.seat
        return super().to_representation(instance)
    
    def get_performance_id(self, obj):
        return self._performance.performance_id
        
    def get_performance_main_image(self, obj):
        return self._performance.main_image if self._performance.main_image else None
    
    def get_performance_title(self, obj):
        return self._performance.title

    def get_performer_name(self, obj):
        return self._performance.performer.performer_name if self._performance.performer else None

    def get_session_datetime(self, obj):
        return self._session.session_datetime
        
    def get_venue_name(self, obj):
        return self._performance.venue_name
    
    def get_seat_number(self, obj):
        return self._seat.seat_number
    
    def get_seat_zone(self, obj):
        return self._seat.seat_zone
            
    def get_seat_grade(self, obj):
        return self._seat.seat_pricing.seat_grade

class AbstractTicketFullInfoSerializer(AbstractTicketInfoSerializer):
    venue_location = serializers.SerializerMethodField()
    seat_price = serializers.SerializerMethodField()

    class Meta(AbstractTicketInfoSerializer.Meta):
        fields = AbstractTicketInfoSerializer.Meta.fields + [
            'venue_location',
            'seat_price',
        ]
        
    def get_venue_location(self, obj):
        return self._performance.venue_location
        
    def get_seat_price(self, obj):
        return self._seat.seat_pricing.price


class TicketInfoSerializer(AbstractTicketInfoSerializer):
    class Meta(AbstractTicketInfoSerializer.Meta):
        model = TicketOwnership

class TicketFullInfoSerializer(AbstractTicketFullInfoSerializer):
    class Meta(AbstractTicketFullInfoSerializer.Meta):
        model = TicketOwnership


class TicketDetailSerializer(TicketFullInfoSerializer):
    nft_token_id = serializers.SerializerMethodField()
    nft_created_datetime = serializers.SerializerMethodField()
    
    class Meta(TicketFullInfoSerializer.Meta):
        fields = TicketFullInfoSerializer.Meta.fields + [
            'ticket',
            'ticket_status',
            
            'nft_token_id',
            'nft_created_datetime', # 티켓 발행 일시 (블록체인에서 불러옴)
        ]

    def get_nft_token_id(self, obj):
        return self._ticket.nft_token_id

    def get_nft_created_datetime(self, obj):
        nft_token_id = self._ticket.nft_token_id
        ticket_info = get_ticket_info_by_token_id(nft_token_id)
        return datetime.fromtimestamp(ticket_info.issueTimestamp)


class OwnedTicketListSerializer(TicketInfoSerializer):
    class Meta(TicketInfoSerializer.Meta):
        fields = TicketInfoSerializer.Meta.fields + [
            'ticket',

            'ticket_status', # 상태 (입장 예정 / 양도 중 / 사용 완료 / 만료)
            'complete_datetime', # (사용 완료면) 입장 시각
            
            'transfer_ticket', # (양도 중이면) 양도 티켓 id
        ]

  
class AbstractPaymentInfoSerializer(AbstractTicketInfoSerializer):
    payment_status = serializers.SerializerMethodField()
    payment_created_at = serializers.SerializerMethodField()
    
    # 결제정보: 공통
    payment_number = serializers.SerializerMethodField()
    price = serializers.SerializerMethodField()
    mothod = serializers.SerializerMethodField()
    payment_datetime = serializers.SerializerMethodField()

    # 결제정보: 입금 대기
    deposit_account = serializers.SerializerMethodField()
    deposit_deadline = serializers.SerializerMethodField()

    # 결제정보: 환불
    refund_finish_datetime = serializers.SerializerMethodField()
    
    class Meta(TicketInfoSerializer.Meta):
        fields = TicketInfoSerializer.Meta.fields + [
            'ticket',
            'payment',
            'payment_type',
            
            'payment_status',
            'payment_created_at',
            
            # 결제정보: 공통
            "payment_number",
            "price",
            "mothod",
            "payment_datetime",
            
            # 결제정보: 입금 대기
            "deposit_account",
            "deposit_deadline",
            
            # 결제정보: 환불
            "refund_finish_datetime",
        ]
    
    def to_representation(self, instance): # 관련 객체들을 미리 조회해서 캐시
        self._payment = instance.payment
        self._payment_status = self._payment.status if self._payment else None
        return super().to_representation(instance)
    
    def get_payment_status(self, obj): 
        return self._payment_status if self._payment else None
    
    def get_payment_created_at(self, obj): 
        return self._payment.created_at if self._payment else None
    
    # 결제정보: 공통
    def get_payment_number(self, obj):
        return self._payment.payment_number if self._payment else None
    def get_price(self, obj):
        return self._payment.payment_price if self._payment else None
    def get_mothod(self, obj):
        return self._payment.method if self._payment else None
    def get_payment_datetime(self, obj):
        return self._payment.paid_at if self._payment else None
    
    # FIXME: PG사 실제 연결 후 (무통장입금, 환불) 구현
    # 결제정보: 입금 대기
    def get_deposit_account(self, obj):
        return "신한 100-123-123456" if obj.payment_type == 'buy_ticket' and self._payment_status == 'in_progress' else None
    def get_deposit_deadline(self, obj):
        return "2025-09-04 00:00:00" if obj.payment_type == 'buy_ticket' and self._payment_status == 'in_progress' else None
    
    # 결제정보: 환불
    def get_refund_finish_datetime(self, obj): 
        return "2025-09-02 00:00:00" if obj.payment_type in ['cancel_ticket', 'sell_transfer_ticket'] and self._payment_status == 'completed' else None

class PaymentInfoSerializer(AbstractPaymentInfoSerializer):
    archived_at = serializers.SerializerMethodField()
    cancel_request_reason = serializers.SerializerMethodField()
    
    class Meta(AbstractPaymentInfoSerializer.Meta):
        model = TicketOwnership
        fields = AbstractPaymentInfoSerializer.Meta.fields + [
            # TicketOwnership에만 있는 컬럼
            'transfer_ticket',
            # TicketOwnershipHistory에만 있는 컬럼
            "archived_at",
            "cancel_request_reason",
        ]
    
    def get_archived_at(self, obj):
        return None
    def get_cancel_request_reason(self, obj):
        return None

class HistoryPaymentInfoSerializer(AbstractPaymentInfoSerializer):
    transfer_ticket = serializers.SerializerMethodField()
    
    class Meta(AbstractPaymentInfoSerializer.Meta):
        
        model = TicketOwnershipHistory
        fields = AbstractPaymentInfoSerializer.Meta.fields + [
            # TicketOwnership에만 있는 컬럼
            'transfer_ticket',
            # TicketOwnershipHistory에만 있는 컬럼
            "archived_at",
            "cancel_request_reason",
        ]
    
    def get_transfer_ticket(self, obj):
        return None


class MyPageSerializer(serializers.ModelSerializer):
    owned_tickets_count = serializers.SerializerMethodField()
    payment_history_count = serializers.SerializerMethodField()
    
    class Meta:
        model = User
        fields = [
            'user_id',
            'profile_image', # 사용자 프로필 사진
            'full_name', # 사용자명 (DID 기반 실명 또는 닉네임) #XXX: 일단은 DB에 저장된 실명으로
            'verification_level', # 인증 등급
            'owned_tickets_count', # 티켓 개수 (보유 이력 개수)
            'payment_history_count', # 구매 이력 (전체 이력 개수)
        ]
    
    
    def to_representation(self, instance): # 관련 객체들을 미리 조회해서 캐시
        ticket_ownerships = TicketOwnership.objects.filter(user = instance.user_id)
        self._ticket_ownerships_len = len(ticket_ownerships)
        return super().to_representation(instance)
    
    def get_owned_tickets_count(self, obj):
        return self._ticket_ownerships_len
        
    def get_payment_history_count(self, obj):
        ticket_ownership_historys = TicketOwnershipHistory.objects.filter(user = obj.user_id)
        return self._ticket_ownerships_len + len(ticket_ownership_historys)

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

################## 입장 API 추가 (CX 방식) ####################### 

class VerifyGateSerializer(serializers.Serializer):
    ticket_id = serializers.IntegerField(required=True)
    gate_id = serializers.IntegerField(required=True)