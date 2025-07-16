from django.shortcuts import render
from rest_framework import status, views
from rest_framework.response import Response
from .serializers import PerformanceScheduleSerializer
from performance.models import *
from ticket.models import *
from transfer.models import TransferTicket
from .serializers import *
from django.shortcuts import get_object_or_404
from .utils import parse_seat_number
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
from django.db.models import Case, When, Value, CharField, IntegerField, Exists, OuterRef, Subquery
from django.utils import timezone
from django.utils.dateparse import parse_date
from .blockchain_service import mint_ticket
import time

# Create your views here.
class PerformanceScheduleView(views.APIView):
    """
    공연 세션 조회 API
    """
    def get(self, request, performance_id, format=None):
        performance = get_object_or_404(Performance, performance_id=performance_id)
        serializer = PerformanceScheduleSerializer(performance)
        return Response(serializer.data, status=status.HTTP_200_OK)

class PerformanceSeatDetailView(views.APIView):
    """
    공연 세션의 좌석 상세 정보 조회 API
    """
    def get(self, request, performance_id, performance_session_id):
        session = get_object_or_404(PerformanceSession, pk=performance_session_id, performance_id=performance_id)
        performance = session.performance

        performer_name = performance.performer.performer_name if performance.performer else None
        seat_pricings = SeatPricing.objects.filter(performance=performance)

        seat_pricing_info_list = []

        for sp in seat_pricings:
            # 등급에 해당하는 좌석 (해당 세션 기준)
            seats = Seat.objects.filter(seat_pricing=sp, performance_session=session)

            reserved_seat_ids = set(Ticket.objects.filter(performance_session=session, seat__in=seats).values_list('seat_id', flat=True))

            zone_dict = {}

            for seat in seats:
                zone = seat.seat_zone
                if zone not in zone_dict:
                    zone_dict[zone] = {
                        'seat_zone': zone,
                        'seat_grade': sp.seat_grade,
                        'price': sp.price,
                        'total_seats': 0,
                        'reserved_seats': 0,
                    }

                zone_dict[zone]['total_seats'] += 1
                if seat.seat_id in reserved_seat_ids:
                    zone_dict[zone]['reserved_seats'] += 1

            # zone별 잔여석 계산해서 리스트로 변환
            zones_info = []
            for zone, info in zone_dict.items():
                zones_info.append({
                    'seat_zone': info['seat_zone'],
                    'seat_grade': info['seat_grade'],
                    'price': info['price'],
                    'remaining_seats': info['total_seats'] - info['reserved_seats'],
                })

            seat_pricing_info_list.extend(zones_info)

        data = {
            'performance_id': performance.performance_id,
            'title': performance.title,
            'performer_name': performer_name,
            'venue_name': performance.venue_name,
            'session_datetime': session.session_datetime,
            'seat_pricing_info': seat_pricing_info_list,
        }

        serializer = PerformanceSeatDetailSerializer(data)
        return Response(serializer.data, status=status.HTTP_200_OK)
class SeatZoneLayoutView(views.APIView):
    """
    공연 세션의 특정 좌석 구역의 좌석 배치 정보 조회
    """
    def get(self, request, performance_id, performance_session_id, seat_zone):
        # 세션 조회
        session = get_object_or_404(PerformanceSession, pk=performance_session_id, performance_id=performance_id)

        # 해당 구역의 좌석 조회
        seats = Seat.objects.filter(performance_session=session, seat_zone=seat_zone).order_by('seat_number')

        if not seats.exists():
            return Response({"detail": "No seats found for this zone."}, status=status.HTTP_404_NOT_FOUND)

        # 좌석 번호 파싱해 최대 행과 열 구하기
        rows = set()
        cols = set()
        seat_numbers_set = set()
        for seat in seats:
            row, col = parse_seat_number(seat.seat_number)
            if row and col:
                rows.add(row)
                cols.add(col)
                seat_numbers_set.add(seat.seat_number)

        sorted_rows = sorted(rows)
        sorted_cols = sorted(cols)

        seat_pricing = SeatPricing.objects.filter(performance=session.performance, seat_grade=seats.first().seat_pricing.seat_grade).first()
        price = seat_pricing.price if seat_pricing else None

        reserved_seat_ids = set(Ticket.objects.filter(performance_session=session, seat__in=seats).values_list('seat_id', flat=True))

        seat_layout = []
        for row in sorted_rows:
            row_list = []
            for col in sorted_cols:
                seat_name = f"{row}{col}"
                if seat_name in seat_numbers_set:
                    seat_obj = seats.get(seat_number=seat_name)
                    is_reserved = seat_obj.seat_id in reserved_seat_ids
                    seat_status = 'reserved' if is_reserved else seat_obj.reservation_status
                    row_list.append({
                        "seat_number": seat_name,
                        "reservation_status": seat_status
                    })
                else:
                    row_list.append({
                        "seat_number": seat_name,
                        "reservation_status": "not_exist"
                    })
            seat_layout.append({
                "row": row,
                "seats": row_list
            })

        data = {
            "performance_id": performance_id,
            "performance_session_id": performance_session_id,
            "seat_zone": seat_zone,
            "price": price,
            "max_row": sorted_rows[-1],
            "max_col": sorted_cols[-1],
            "seat_layout": seat_layout
        }

        return Response(data, status=status.HTTP_200_OK)

class TicketCreateView(views.APIView):
    """
    티켓 발행 요청 API
    """
    @swagger_auto_schema(
        request_body=TicketCreateSerializer,
        responses={201: openapi.Response('티켓 발행 성공')}
    )
    def post(self, request):
        serializer = TicketCreateSerializer(data=request.data)
        if serializer.is_valid():
            ticket = serializer.save()

            user = ticket.user
            seat = ticket.seat
            session = ticket.performance_session

            # DID
            did = user.login_id
            # 공연 id
            concert_id = session.performance.performance_id
            # 세션 id
            session_id = session.performance_session_id
            # 좌석 번호
            seat_number = seat.seat_number
            # 가격 (SeatPricing의 price)
            price = seat.seat_pricing.price
            # session datetime → unix timestamp (int)
            datetime_ts = int(session.session_datetime.timestamp())

            # auth_level 문자열 → uint8 매핑
            AUTH_LEVEL_MAP = {
                'none': 0,
                'general': 1,
                'mobile_id': 2,
                'mobile_id_totally': 3,
            }
            auth_level_int = AUTH_LEVEL_MAP.get(user.identity_verification_method, 0)

            # public_key 임시값
            public_key = "TEMP_PUBLIC_KEY"
            # last_verification_datetime → unix timestamp or 0
            auth_timestamp_ts = int(user.last_verification_datetime.timestamp()) if user.last_verification_datetime else 0

            tx_hash = mint_ticket(
                did,
                concert_id,
                session_id,
                seat_number,
                price,
                datetime_ts,
                auth_level_int,
                public_key,
                auth_timestamp_ts,
            )

            ticket.transaction_hash = tx_hash
            ticket.nft_status = 'pending'
            ticket.save()

            return Response({
                "nft_ticket_id": ticket.nft_ticket_id,
                "nft_status": ticket.nft_status,
                "transaction_hash": tx_hash,
            }, status=status.HTTP_201_CREATED)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class OwnedTicketListView(views.APIView):
    """
    내 티켓 목록 (상태 필터)
    """
    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "user_id": openapi.Schema(type=openapi.TYPE_INTEGER),
                "oned_ticket_state": openapi.Schema(
                    type=openapi.TYPE_STRING,
                    enum=['pending', 'transferring', 'completed'],
                    description="티켓 상태 (pending: 입장 예정, transferring: 양도 중, completed: 사용 완료)"
                ),
            },
            required=["user_id"],
            example={"user_id":1, "owned_ticket_state":"pending"}
        )
    )
    def post(self, request, format=None):
        user_id = request.data.get('user_id')
        owned_ticket_state = request.data.get('state')
        
        transfer_subquery = TransferTicket.objects.filter(
            nft_ticket=OuterRef('pk'),
            transfer_status__in=['pending', 'in_progress']
        ).order_by('-created_datetime')
        
        owned_ticket_list = Ticket.objects.filter(
            user__user_id = user_id,
            is_disabled = False # 현재 소유한 티켓만
        ).annotate(
            owned_ticket_state = Case( 
                When(
                    Exists(transfer_subquery),
                    then=Value('transferring') # 양도 중
                ),
                When(
                    performance_session__session_datetime__lte=timezone.now(),
                    then=Value('completed') # 사용 완료
                ),
                default=Value('pending'), # 입장 예정
                output_field=CharField()
            ),
            transfer_ticket_id = Case(
                When(
                    Exists(transfer_subquery),
                    then=Subquery(transfer_subquery.values('transfer_ticket_id')[:1])
                ),
                default=Value(None),
                output_field=IntegerField(null=True)
            )
        )
        
        # 상태 필터
        if owned_ticket_state:
            owned_ticket_list = owned_ticket_list.filter(owned_ticket_state=owned_ticket_state) #FIXME: owned_ticket_state는 annotation이라 이걸로 filter 불가능
        
        serializer = OwnedTicketListSerializer(owned_ticket_list, many=True)
        data = serializer.data
        return Response(data, status=status.HTTP_200_OK)

class PaymentHistoryView(views.APIView):
    """
    구매 이력 (상태 필터, 기간 필터)
    """
    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "user_id": openapi.Schema(type=openapi.TYPE_INTEGER),
                "payment_type": openapi.Schema(type=openapi.TYPE_STRING),
                "start_date": openapi.Schema(type=openapi.TYPE_STRING),
                "end_date": openapi.Schema(type=openapi.TYPE_STRING),
            },
            required=["user_id"],
            example={"user_id":1, "payment_type":None, "start_date":None, "end_date":None}
        )
    )
    def post(self, request, format=None):
        user_id = request.data.get('user_id')
        payment_type = request.data.get('payment_type')
        start_date = request.data.get('start_date')
        end_date = request.data.get('end_date')
        
        user = get_object_or_404(User, user_id=user_id)
        
        payment_history = Payment.objects.filter(
            user__user_id = user_id
        )
        # return Response({"data":payment_history.count}, status=status.HTTP_200_OK)
        # 타입 필터
        if payment_type:
            payment_history = payment_history.filter(type=payment_type)
        
        # 기간 필터
        if start_date:
            payment_history = payment_history.filter(created_at__gte=parse_date(start_date))
        if end_date:
            payment_history = payment_history.filter(created_at__lte=parse_date(end_date))
        
        serializer = PaymentHistorySerializer(payment_history, many=True)
        data = serializer.data
        return Response(data, status=status.HTTP_200_OK)

class TicketDetailView(views.APIView):
    """
    티켓 상세 정보 조회
    """
    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "nft_ticket_id": openapi.Schema(type=openapi.TYPE_STRING),
            },
            required=["nft_ticket_id"],
            example={"nft_ticket_id": "0xa0b869-91c6-218b-36c1d-19d4aeb0c"}
        )
    )
    def post(self, request, format=None):
        nft_ticket_id = request.data.get('nft_ticket_id')
        
        nft_ticket = get_object_or_404(Ticket, nft_ticket_id=nft_ticket_id)
        serializer = TicketDetailSerializer(nft_ticket)
        data = serializer.data
        return Response(data, status=status.HTTP_200_OK)


class TicketCancelView(views.APIView):
    """
    티켓 취소
    """
    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "user_id": openapi.Schema(type=openapi.TYPE_INTEGER),
                "nft_ticket_id": openapi.Schema(type=openapi.TYPE_STRING),
                "cancel_reason": openapi.Schema(type=openapi.TYPE_STRING),
            },
            required=["user_id", "nft_ticket_id"],
            example={"user_id": 1, "nft_ticket_id": "0xa0b869-91c6-218b-36c1d-19d4aeb0c", "cancel_reason": "개인 사유"}
        )
    )
    def post(self, request, format=None):
        user_id = int(request.data.get('user_id'))
        nft_ticket_id = request.data.get('nft_ticket_id')
        cancel_reason = request.data.get('cancel_reason')
        
        nft_ticket = get_object_or_404(Ticket, nft_ticket_id=nft_ticket_id)
        
        # 티켓 주인이 아니거나, 이미 비활성화된 티켓이면 403 FORBIDDEN
        if user_id != nft_ticket.user.user_id:
            return Response({"error": "The user is not the ticket owner."}, status=status.HTTP_403_FORBIDDEN)
        if nft_ticket.is_disabled:
            return Response({"error": "Ticket is already cancelled or transfered."}, status=status.HTTP_403_FORBIDDEN)
        
        # TODO: NFT 티켓 취소, 환불 처리
        
        # DB에 반영
        nft_ticket.is_disabled = True
        nft_ticket.cancel_request_datetime = timezone.now()
        if cancel_reason:
            nft_ticket.cancel_request_reason = cancel_reason
        nft_ticket.save()
        
        return Response(
            {
                "message": "티켓 취소 성공",
            },
            status=status.HTTP_200_OK
        )