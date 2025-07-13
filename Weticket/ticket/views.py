from django.shortcuts import render
from rest_framework import status, views
from rest_framework.response import Response
from .serializers import PerformanceScheduleSerializer
from performance.models import *
from ticket.models import Ticket
from .serializers import *
from django.shortcuts import get_object_or_404
from .utils import parse_seat_number
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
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
            return Response({
                "nft_ticket_id": ticket.nft_ticket_id,
                "nft_status": "pending"
            }, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class TicketDetailView(views.APIView):
    """
    티켓 상세 정보 조회
    """
    def post(self, request, format=None):
        nft_ticket_id = request.data.get('nft_ticket_id')
        
        nft_ticket = get_object_or_404(Ticket, nft_ticket_id=nft_ticket_id)
        serializer = TicketDetailSerializer(nft_ticket)
        data = serializer.data
        return Response(data, status=status.HTTP_200_OK)