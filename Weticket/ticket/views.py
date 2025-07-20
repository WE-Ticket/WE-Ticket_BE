from django.shortcuts import render
from rest_framework import status, views
from rest_framework.response import Response
from .serializers import PerformanceScheduleSerializer
from performance.models import *
from ticket.models import Ticket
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
from django.utils import timezone
import os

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
                        "seat_id" : seat_obj.seat_id,
                        "seat_number": seat_name,
                        "reservation_status": seat_status
                    })
                else:
                    row_list.append({
                        "seat_id" : seat_obj.seat_id,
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
            data = serializer.validated_data

            user = data['user']
            seat = data['seat']
            session = data['performance_session']

            did = user.did
            performance_id = session.performance.performance_id
            session_id = session.performance_session_id
            seat_number = seat.seat_number
            price = seat.seat_pricing.price
            datetime_ts = int(session.session_datetime.timestamp())


            auth_level = user.verification_level
            public_key = "TEMP_PUBLIC_KEY"
            auth_timestamp_ts = int(user.last_verification_datetime.timestamp()) if user.last_verification_datetime else 0

            try:
                # 1. NFT 발행 시도 → 트랜잭션 해시, token_id 받음
                tx_hash, token_id = mint_ticket(
                    did,
                    performance_id,
                    session_id,
                    seat_number,
                    price,
                    datetime_ts,
                    auth_level,
                    public_key,
                    auth_timestamp_ts,
                )

                # 2. NFT 발행 성공 후에 티켓 DB 생성
                ticket = Ticket.objects.create(
                    user=user,
                    performance_session=session,
                    seat=seat,
                    payment_info=data.get('payment_info', {}),
                    transaction_hash=tx_hash,
                    nft_token_id=token_id,
                    nft_status='minted'
                )

            except Exception as e:
                print(f"NFT 발행 실패: {e}")
                return Response({"error": "NFT 발행 실패"}, status=status.HTTP_400_BAD_REQUEST)

            return Response({
                "ticket_id": ticket.ticket_id,
                "nft_status": ticket.nft_status,
                "transaction_hash": ticket.transaction_hash,
                "nft_token_id": ticket.nft_token_id,

                # 공연 관련
                "performance_title" : session.performance.title,
                "performer_name": session.performance.performer.performer_name,
                "session_datetime": session.session_datetime.strftime("%Y-%m-%d %H:%M:%S"),
                "venue_name" : session.performance.venue_name,

                # 좌석 관련
                "seat_zone" : seat.seat_zone,
                "seat_number" : seat.seat_number,
                "seat_grade": seat.seat_pricing.seat_grade,

                # 블록체인 관련
                "contract_address" : os.getenv("NFT_CONTRACT_ADDRESS"),
                "blockchain_network" : "sepolia",
                "issued_at": localtime(timezone.now()).strftime("%Y-%m-%d %H:%M:%S"),

                # 사용자 관련
                "verification_level" : user.verification_level
            }, status=status.HTTP_201_CREATED)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class TicketMintCallbackView(views.APIView):
    """
    블록체인에서 티켓 발행 완료 후 tokenId, tx hash, DID를 콜백으로 전달받는 API
    """
    def post(self, request):
        token_id = request.data.get("token_id")
        tx_hash = request.data.get("transaction_hash")
        did = request.data.get("did")

        if not token_id or not tx_hash or not did:
            return Response(
                {"error": "token_id, transaction_hash, did가 모두 필요합니다."},
                status=status.HTTP_400_BAD_REQUEST
            )
        try:
            ticket = Ticket.objects.get(nft_token_id=token_id)
            if not ticket:
                return Response({"error": "nft 토큰 id에 맞는 티켓이 없습니다."}, status=status.HTTP_404_NOT_FOUND)
            
            # 티켓 정보 업데이트
            ticket.transaction_hash = tx_hash
            ticket.nft_status = 'issued'
            ticket.save()
        except Ticket.DoesNotExist:
            return Response({"error": "Ticket not found"}, status=status.HTTP_404_NOT_FOUND)

        return Response({"status": "success"}, status=status.HTTP_200_OK)


class TicketOwnedListView(views.APIView):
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
        
        serializer = TicketOwnedListSerializer(owned_ticket_list, many=True)
        data = serializer.data
        return Response(data, status=status.HTTP_200_OK)

class TicketTouchedListView(views.APIView):
    """
    구매 이력 (상태 필터, 기간 필터)
    """
    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "user_id": openapi.Schema(type=openapi.TYPE_INTEGER),
                "touched_ticket_state": openapi.Schema(
                    type=openapi.TYPE_STRING,
                    enum=['bought', 'selled', 'cancelled'],
                    description="티켓 상태 ('bought': 구매 (예매/양도 구매), 'selled': 판매 (양도 완료), 'cancelled':  취소/환불 (예매 취소))"
                ),
                "start_date": openapi.Schema(type=openapi.TYPE_STRING),
                "end_date": openapi.Schema(type=openapi.TYPE_STRING),
            },
            required=["user_id"],
            example={"user_id":1, "owned_ticket_state":None, "start_date":None, "end_date":None}
        )
    )
    def post(self, request, format=None):
        user_id = request.data.get('user_id')
        touched_ticket_state = request.data.get('state')
        start_date = request.data.get('start_date')
        end_date = request.data.get('end_date')
        
        transfer_subquery = TransferTicket.objects.filter(
            nft_ticket=OuterRef('pk'),
        )
        transfer_subquery2 = transfer_subquery.filter(
            transfer_status='completed'
        )
        
        touched_ticket_list = Ticket.objects.filter(
            user__user_id = user_id # 현재 소유권과 상관없이, 사용자가 거쳐간 티켓
        ).annotate(
            touched_ticket_state = Case(
                When(
                    is_disabled = False,
                    then=Value('bought') # 구매 (예매, 양도 구매)
                ),
                When(
                    Exists(transfer_subquery2),
                    then=Value('selled') # 판매 (양도 완료)
                ),
                default=Value('cancelled'), # 취소/환불 (예매 취소)
                output_field=CharField()
            ),
            transfer_ticket_id = Case(
                When(
                    Exists(transfer_subquery),
                    then=Subquery(transfer_subquery.order_by('-created_datetime')[:1].values('transfer_ticket_id'))
                ),
                default=Value(None),
                output_field=IntegerField(null=True)
            )
        )
        
        # 상태 필터
        if touched_ticket_state:
            touched_ticket_list = touched_ticket_list.filter(touched_ticket_state=touched_ticket_state)
            
        # TODO: 기간 입력된 경우 추가 필터링
        # 아래는 공연 일시로 필터링 걸어놨는데, 원래는 결제 일시 기준으로 필터 걸어야 함.
        # if start_date:
        #     touched_ticket_list = touched_ticket_list.filter(performance_session__session_datetime__gte=parse_date(start_date))
        # if end_date:
        #     touched_ticket_list = touched_ticket_list.filter(performance_session__session_datetime__lte=parse_date(end_date))
        
        serializer = TicketTouchedListSerializer(touched_ticket_list, many=True)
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
    
class VerifyEntryByNFCView(views.APIView):
    """
    NFC 태그 화면
    """

    @swagger_auto_schema(
        request_body=openapi.Schema(
            type = openapi.TYPE_OBJECT,
            required=['user_id', 'ticket_id'],
            properties={
                'user_id' : openapi.Schema(type=openapi.TYPE_INTEGER, description='사용자 ID'),
                'ticket-id': openapi.Schema(type=openapi.TYPE_STRING, description='NFT 티켓 ID'),
            }
        ),
        responses={
            200: openapi.Response(
                description='입장 성공 여부 반환',
                examples={
                    "application/json": {"success": True}
                }
            )
        }
    )

    def post(self, request):
        user_id = request.data.get('user_id')
        ticket_id = request.data.get('ticket_id')

        if not user_id or not ticket_id:
            return Response({"success" : False, "message": "user_id와 ticket_id는 필수 값입니다"})
        
        try: 
            user = User.objects.get(user_id=user_id)
            ticket = Ticket.objects.get(ticket_id=ticket_id)

            if ticket.user != user:
                return Response({"success": False, "message": "티켓과 유저 정보가 일치하지 않습니다."}, status=status.HTTP_403_FORBIDDEN)
            
            #####################
            #블록체인 검증 로직 삽입#
            #####################

            # 성공 시
            ticket.ticket_status = 'completed'
            ticket.complete_datetime = timezone.now()
            ticket.save()
            
            return Response({"success": True})
            
        except User.DoesNotExist:
            return Response({"success": False, "message": "존재하지 않는 사용자입니다."}, status=status.HTTP_404_NOT_FOUND)
        except Ticket.DoesNotExist:
            return Response({"success": False, "message": "존재하지 않는 티켓입니다."}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({"success": False, "message": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
class ManualVerifyInfoView(views.APIView):
    """
    수동 검표 로딩 화면
    """

    @swagger_auto_schema(
        request_body=ManualVerifyInfoRequestSerializer,
        responses={200: ManualVerifyInfoResponseSerializer}
    )
    def post(self, request):
        serializer = ManualVerifyInfoRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user_id = serializer.validated_data['user_id']
        ticket_id = serializer.validated_data['ticket_id']

        try:
            user = User.objects.get(id=user_id)
            ticket = Ticket.objects.get(nft_ticket_id=ticket_id)

            if ticket.user != user:
                return Response({"message": "티켓과 사용자 정보가 일치하지 않습니다."}, status=status.HTTP_403_FORBIDDEN)

            res_data = {
                "full_name": user.full_name,
                "birth_date": user.birth_date,
                "sex": user.sex,
                "phone_number": user.phone_number,
                "verification_level": user.verification_level,
            }

            return Response(res_data, status=status.HTTP_200_OK)
        except User.DoesNotExist:
            return Response({"message": "존재하지 않는 사용자입니다."}, status=status.HTTP_404_NOT_FOUND)
        except Ticket.DoesNotExist:
            return Response({"message": "존재하지 않는 티켓입니다."}, status=status.HTTP_404_NOT_FOUND)


class ManualVerifyCheckView(views.APIView):
    """
    수동 검표 확인 코드 화면
    """

    @swagger_auto_schema(
        request_body=ManualVerifyCheckRequestSerializer,
        responses={200: ManualVerifyCheckResponseSerializer}
    )
    def post(self, request):
        serializer = ManualVerifyCheckRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user_id = serializer.validated_data['user_id']
        ticket_id = serializer.validated_data['ticket_id']
        validator_auth_code = serializer.validated_data['validator_auth_code']

        try:
            user = User.objects.get(id=user_id)
            ticket = Ticket.objects.get(nft_ticket_id=ticket_id)

            if ticket.user != user:
                return Response(
                    {"success": False, "message": "티켓과 사용자 정보가 일치하지 않습니다."},
                    status=status.HTTP_403_FORBIDDEN
                )

            # 검표 코드 일치 여부 확인
            if ticket.performance_session.validator_auth_code != validator_auth_code:
                return Response(
                    {"success": False, "message": "검표 코드가 일치하지 않습니다."},
                    status=status.HTTP_403_FORBIDDEN
                )

            # 입장 처리
            ticket.ticket_status = 'completed'
            ticket.complete_datetime = timezone.now()
            ticket.save()

            return Response({"success": True}, status=status.HTTP_200_OK)

        except User.DoesNotExist:
            return Response(
                {"success": False, "message": "존재하지 않는 사용자입니다."},
                status=status.HTTP_404_NOT_FOUND
            )
        except Ticket.DoesNotExist:
            return Response(
                {"success": False, "message": "존재하지 않는 티켓입니다."},
                status=status.HTTP_404_NOT_FOUND
            )