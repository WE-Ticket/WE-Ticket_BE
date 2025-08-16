from django.shortcuts import render
from rest_framework import status, views
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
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
from .blockchain_service import mint_ticket, get_did_by_token_id
import time
import os
from dotenv import load_dotenv
import base64
import json
import random
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync
from django.db import transaction

load_dotenv()
# Create your views here.
class PerformanceScheduleView(views.APIView):
    permission_classes = [IsAuthenticated]

    """
    공연 세션 조회 API
    """
    def get(self, request, performance_id, format=None):
        performance = get_object_or_404(Performance, performance_id=performance_id)
        serializer = PerformanceScheduleSerializer(performance)
        return Response(serializer.data, status=status.HTTP_200_OK)

class PerformanceSeatDetailView(views.APIView):
    permission_classes = [IsAuthenticated]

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

            reserved_seat_ids = set(seats.exclude(reservation_status='available').values_list('seat_id', flat=True))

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
    permission_classes = [IsAuthenticated]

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

        reserved_seat_ids = set(seats.exclude(reservation_status='available').values_list('seat_id', flat=True))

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
                        "seat_row" : row,
                        "seat_column": col,
                        "reservation_status": seat_status
                    })
                else:
                    row_list.append({
                        "seat_id" : seat_obj.seat_id,
                        "seat_row" : row,
                        "seat_column": col,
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
    # permission_classes = [IsAuthenticated]

    """
    티켓 발행 요청 API
    """
    @swagger_auto_schema(
        request_body=TicketCreateSerializer,
        responses={201: openapi.Response('티켓 발행 성공')}
    )
    def post(self, request):
        serializer = TicketCreateSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response({
                "error": "유효하지 않은 입력값입니다.",
                "details": serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        
        data = serializer.validated_data

        try:
            user = data['user']
            seat = data['seat']
            session = data['performance_session']
            payment_number = data['payment_number']
        except KeyError as e:
            return Response({
                "error": f"필수 데이터 누락: {str(e)}"
            }, status=status.HTTP_400_BAD_REQUEST)

        # 결제 검증
        payment = sync_payment(payment_number)
        if payment is None:
            return Response({"error": "결제 동기화에 실패했습니다."}, status=status.HTTP_400_BAD_REQUEST)

        # 티켓 발행
        did = user.did
        performance_id = session.performance.performance_id
        session_id = session.performance_session_id
        seat_number = seat.seat_number
        seat_id = seat.seat_id
        auth_level = user.verification_level
        public_key = "TEMP_PUBLIC_KEY"
        auth_timestamp_ts = int(user.last_verification_datetime.timestamp()) if user.last_verification_datetime else 0

        # 트랜잭션 없이 먼저 상태 확인
        if seat.reservation_status != 'available':
            return Response({
                "error": "해당 좌석은 이미 예약되었거나 판매되었습니다."
            }, status=status.HTTP_409_CONFLICT)
        
        try:
            row, col = parse_seat_number(seat_number)
        except Exception as e:
            return Response({
                "error": "좌석 번호 파싱 실패",
                "details": str(e)
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            price = seat.seat_pricing.price
        except Exception as e:
            return Response({
                "error": "좌석 가격 정보를 불러올 수 없습니다.",
                "details": str(e)
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            datetime_ts = int(session.session_datetime.timestamp())
        except Exception as e:
            return Response({
                "error": "공연 일시 정보 오류",
                "details": str(e)
            }, status=status.HTTP_400_BAD_REQUEST)
        
        
        try :
            with transaction.atomic():
                # select_for_update()로 해당 좌석 레코드에 쓰기 잠금 설정
                # 이 트랜잭션이 끝날 때까지 다른 요청은 이 좌석에 접근을 대기
                seat = Seat.objects.select_for_update().get(seat_id=seat_id)
                if seat.reservation_status != 'available':
                    return Response({
                        "error": "해당 좌석은 이미 예약되었거나 판매되었습니다."
                    }, status=status.HTTP_409_CONFLICT)
                seat.reservation_status = 'reserved'
                seat.save() 

            try:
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
            except Exception as e:
                # 민팅 실패 시 트랜잭션이 롤백되어 좌석 점유가 자동으로 해제
                import traceback
                error_message = traceback.format_exc()
                error_lines = error_message.splitlines()
                return Response({
                    "error": "NFT 발행 실패",
                    "details": error_lines
                }, status=status.HTTP_400_BAD_REQUEST)

            try:
                ticket = Ticket.objects.create(
                    performance_session=session,
                    seat=seat,
                    transaction_hash=tx_hash,
                    nft_token_id=token_id,
                    nft_status='issued'
                )
                ticket_ownership = TicketOwnership.objects.create(
                    ticket=ticket,
                    user=user,
                    payment_type='buy_ticket'
                )
                seat.reservation_status='sold'
                seat.save()
            except Exception as e:
                return Response({
                    "error": "티켓 DB 저장 실패",
                    "details": str(e)
                }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        except Exception as e:
            return Response({"error": "티켓 발행 중 오류가 발생했습니다.", "details": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        try:
            ticket = Ticket.objects.create(
                performance_session=session,
                seat=seat,
                transaction_hash=tx_hash,
                nft_token_id=token_id,
                nft_status='issued'
            )
            ticket_ownership = TicketOwnership.objects.create(
                ticket=ticket,
                user=user,
                payment_type='buy_ticket',
                payment = payment
            )
            seat.reservation_status='sold'
            seat.save()
        except Exception as e:
            return Response({
                "error": "티켓 DB 저장 실패",
                "details": str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        return Response({
                "ticket_id": ticket.ticket_id,
                "nft_status": ticket.nft_status,
                "transaction_hash": ticket.transaction_hash,
                "nft_token_id": ticket.nft_token_id,
                "performance_title": session.performance.title,
                "performer_name": session.performance.performer.performer_name,
                "session_datetime": session.session_datetime.strftime("%Y-%m-%d %H:%M:%S"),
                "venue_name": session.performance.venue_name,
                "seat_zone": seat.seat_zone,
                "seat_row": row,
                "seat_column": col,
                "seat_grade": seat.seat_pricing.seat_grade,
                "contract_address": os.getenv("NFT_CONTRACT_ADDRESS"),
                "blockchain_network": "sepolia",
                "issued_at": localtime(timezone.now()).strftime("%Y-%m-%d %H:%M:%S"),
                "verification_level": user.verification_level
            }, status=status.HTTP_201_CREATED)    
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
        except Ticket.DoesNotExist:
            return Response({"error": "Ticket not found"}, status=status.HTTP_404_NOT_FOUND)

        return Response({"status": "success"}, status=status.HTTP_200_OK)

class MyPageView(views.APIView):
    permission_classes = [IsAuthenticated]
    """
    마이페이지 정보 조회
    """
    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "user_id": openapi.Schema(type=openapi.TYPE_INTEGER),
            },
            required=["user_id"],
            example={"user_id":1}
        )
    )
    def post(self, request, format=None):
        user_id = request.data.get('user_id')
        
        user = get_object_or_404(User, user_id=user_id)
        
        serializer = MyPageSerializer(user)
        data = serializer.data
        return Response(data, status=status.HTTP_200_OK)

class OwnedTicketListView(views.APIView):
    permission_classes = [IsAuthenticated]
    """
    내 티켓 목록 (상태 필터)
    """
    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "user_id": openapi.Schema(type=openapi.TYPE_INTEGER),
                "ticket_status": openapi.Schema(
                    type=openapi.TYPE_STRING,
                    enum=['pending', 'transferring', 'completed', 'expired'],
                    description="티켓 상태 (pending: 입장 예정, transferring: 양도 중, completed: 사용 완료, expired: 만료)"
                ),
            },
            required=["user_id"],
            example={"user_id":1, "ticket_status":"pending"}
        )
    )
    def post(self, request, format=None):
        user_id = request.data.get('user_id')
        ticket_status = request.data.get('ticket_status')

        owned_ticket_list = TicketOwnership.objects.filter(user = user_id)
        
        # 상태 필터
        if ticket_status:
            owned_ticket_list = owned_ticket_list.filter(ticket_status=ticket_status)
        
        serializer = OwnedTicketListSerializer(owned_ticket_list, many=True)
        data = serializer.data
        return Response(data, status=status.HTTP_200_OK)

class PaymentHistoryView(views.APIView):
    permission_classes = [IsAuthenticated]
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
        
        payment_list = TicketOwnership.objects.filter(user = user_id)
        payment_list_history = TicketOwnershipHistory.objects.filter(user = user_id)
        
        # 타입 필터
        if payment_type:
            payment_list = payment_list.filter(payment_type=payment_type)
            payment_list_history = payment_list_history.filter(payment_type=payment_type)
        
        # 기간 필터
        if start_date:
            payment_list = payment_list.filter(payment__created_at__gte=parse_date(start_date))
            payment_list_history = payment_list_history.filter(payment__created_at__gte=parse_date(start_date))
        if end_date:
            payment_list = payment_list.filter(payment__created_at__lte=parse_date(end_date))
            payment_list_history = payment_list_history.filter(payment__created_at__lte=parse_date(end_date))
        
        serializer = PaymentInfoSerializer(payment_list, many=True)
        data = serializer.data
        
        serializer_history = HistoryPaymentInfoSerializer(payment_list_history, many=True)
        data_history = serializer_history.data
        
        return Response(data + data_history, status=status.HTTP_200_OK)


class TicketDetailView(views.APIView):
    permission_classes = [IsAuthenticated]
    """
    티켓 상세 정보 조회
    """
    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "ticket_id": openapi.Schema(type=openapi.TYPE_STRING),
            },
            required=["ticket_id"],
            example={"ticket_id": "1"}
        )
    )
    def post(self, request, format=None):
        ticket_id = request.data.get('ticket_id')
        
        ticket_ownership = get_object_or_404(TicketOwnership, ticket=ticket_id)
        serializer = TicketDetailSerializer(ticket_ownership)
        data = serializer.data
        return Response(data, status=status.HTTP_200_OK)


class TicketCancelView(views.APIView):
    permission_classes = [IsAuthenticated]
    """
    티켓 취소
    """
    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "user_id": openapi.Schema(type=openapi.TYPE_INTEGER),
                "ticket_id": openapi.Schema(type=openapi.TYPE_STRING),
                "cancel_reason": openapi.Schema(type=openapi.TYPE_STRING),
            },
            required=["user_id", "ticket_id"],
            example={"user_id": 1, "ticket_id": "1", "cancel_reason": "개인 사유"}
        )
    )
    def post(self, request, format=None):
        user_id = request.data.get('user_id')
        ticket_id = request.data.get('ticket_id')
        cancel_reason = request.data.get('cancel_reason')
        
        user=get_object_or_404(User, user_id=user_id)
        ticket=get_object_or_404(Ticket, ticket_id=ticket_id)
        old_ticket_ownership = get_object_or_404(TicketOwnership, ticket=ticket_id)
        
        # 티켓 주인이 아니면 403 FORBIDDEN
        if user_id != old_ticket_ownership.user.user_id:
            return Response({"error": "The user is not the ticket owner."}, status=status.HTTP_403_FORBIDDEN)
        
        # DB에 반영
        old_ticket_history = TicketOwnershipHistory.objects.create(
            ticket=ticket,
            user=user,
            payment_type='cancel_ticket',
            payment = old_ticket_ownership.payment,
            cancel_request_reason=cancel_reason if cancel_reason else None
        )
        old_ticket_ownership.delete()
        
        return Response(
            {
                "message": "티켓 취소 성공",
            },
            status=status.HTTP_200_OK
        )
    
################## 입장 API 추가 ###########################

class VerifyEntryByNFCView(views.APIView):
    """
    NFC 태그 입장 검증
    """

    @swagger_auto_schema(
        request_body=VerifyEntryByNFCSerializer,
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
        serializer = VerifyEntryByNFCSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({"success": False, "message": serializer.errors}, status=status.HTTP_400_BAD_REQUEST)

        user_id = serializer.validated_data['user_id']
        ticket_id = serializer.validated_data['ticket_id']

        try:
            user = User.objects.get(user_id=user_id)
            ticket = Ticket.objects.get(ticket_id=ticket_id)
            ticket_ownership = TicketOwnership.objects.get(ticket=ticket)
            
            # 중앙DB에서 소유권 확인
            if ticket_ownership.user != user:
                return Response({"success": False, "message": "티켓과 유저 정보가 일치하지 않습니다."}, status=status.HTTP_403_FORBIDDEN)
            
            # 입장 승인 시 DB 업데이트
            ticket_ownership.ticket_status = 'completed'
            ticket_ownership.complete_datetime = timezone.now()
            ticket_ownership.save()

            return Response({"success": True}, status=status.HTTP_200_OK)

        except User.DoesNotExist:
            return Response({"success": False, "message": "존재하지 않는 사용자입니다."}, status=status.HTTP_404_NOT_FOUND)
        except (Ticket.DoesNotExist, TicketOwnership.DoesNotExist):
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
            user = User.objects.get(user_id=user_id)
            ticket = Ticket.objects.get(ticket_id=ticket_id)
            ticket_ownership = TicketOwnership.objects.get(ticket=ticket)

            # 중앙DB에서 소유권 확인
            if ticket_ownership.user != user:
                return Response({"success": False, "message": "티켓과 유저 정보가 일치하지 않습니다."}, status=status.HTTP_403_FORBIDDEN)

            # 반환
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
        except (Ticket.DoesNotExist, TicketOwnership.DoesNotExist):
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
            user = User.objects.get(user_id=user_id)
            ticket = Ticket.objects.get(ticket_id=ticket_id)
            ticket_ownership = TicketOwnership.objects.get(ticket=ticket)

            # 중앙DB에서 소유권 확인
            if ticket_ownership.user != user:
                return Response({"success": False, "message": "티켓과 유저 정보가 일치하지 않습니다."}, status=status.HTTP_403_FORBIDDEN)

            # 검표 코드 일치 여부 확인
            if ticket.performance_session.validator_auth_code != validator_auth_code:
                return Response(
                    {"success": False, "message": "검표 코드가 일치하지 않습니다."},
                    status=status.HTTP_403_FORBIDDEN
                )

            # 입장 승인 시 DB 업데이트
            ticket_ownership.ticket_status = 'completed'
            ticket_ownership.complete_datetime = timezone.now()
            ticket_ownership.save()

            return Response({"success": True}, status=status.HTTP_200_OK)

        except User.DoesNotExist:
            return Response(
                {"success": False, "message": "존재하지 않는 사용자입니다."},
                status=status.HTTP_404_NOT_FOUND
            )
        except (Ticket.DoesNotExist, TicketOwnership.DoesNotExist):
            return Response(
                {"success": False, "message": "존재하지 않는 티켓입니다."},
                status=status.HTTP_404_NOT_FOUND
            )

################### 입장 API (CX 방식) 추가 ####################

class VerifyGateStartView(views.APIView):
    """
    입장 검증 (CX 방식)
    : NFC 태그 시 입장 시작 --> 게이트에 본인인증 화면 띄우기
    """
    @swagger_auto_schema(
        request_body=VerifyGateSerializer,
        responses={
            200: openapi.Response(
                description='NFC 태그 완료',
                examples={
                    "application/json": {"message": "게이트 모니터에서 본인인증 단계를 시작했습니다."}
                }
            )
        }
    )
    def post(self, request):
        serializer = VerifyGateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        ticket_id = serializer.validated_data['ticket_id']
        gate_id = serializer.validated_data['gate_id']
        
        try:
            # gate_id로 socket으로 통신 중인 게이트를 찾아서
            channel_layer = get_channel_layer()
            group_name = f"gate_{gate_id}"
            
            try:
                ticket = Ticket.objects.get(ticket_id=ticket_id)
                ticket_ownership = TicketOwnership.objects.get(ticket=ticket)
                
                # DB에서 ticket 정보 체크
                if ticket_ownership.ticket_status == 'completed':
                    async_to_sync(channel_layer.group_send)(
                        group_name,
                        {
                            'type': 'entry_result',
                            "success": False,
                            "message": "사용 완료된 티켓입니다."
                        }
                    )
                else:
                    # entry start 신호 보내서 본인인증 시작
                    async_to_sync(channel_layer.group_send)(
                        group_name,
                        {
                            'type': 'entry_start_send', # ticket/consumers.py - GateConsumer 클래스 - entry_start_send 함수로 연결됨
                            'ticket_id': ticket_id,
                        }
                    )
                
            except (Ticket.DoesNotExist, TicketOwnership.DoesNotExist):
                async_to_sync(channel_layer.group_send)(
                    group_name,
                    {
                        'type': 'entry_result',
                        "success": False,
                        "message": "존재하지 않는 티켓입니다."
                    }
                )
            
            return Response({
                "message": "게이트 모니터에서 본인인증 단계를 시작했습니다."
            }, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
from .utils import generate_nonce
class EntryNonceView(views.APIView):
    permission_classes = [IsAuthenticated]
    """
    입장 요청 시 nonce 발행 API
    """

    @swagger_auto_schema(
        operation_summary="입장 요청 - nonce 발행",
        operation_description="user_id, ticket_id, gate_id를 받아 유효성을 확인 후 nonce를 발행합니다.",
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "user_id": openapi.Schema(type=openapi.TYPE_INTEGER, description="사용자 ID"),
                "ticket_id": openapi.Schema(type=openapi.TYPE_INTEGER, description="티켓 ID"),
                "gate_id": openapi.Schema(type=openapi.TYPE_STRING, description="게이트 ID")
            },
            required=["user_id", "ticket_id", "gate_id"],
            example={"user_id": 1, "ticket_id": 1, "gate_id": "C"}
        ),
        responses={
            200: openapi.Response(
                description="Nonce 발행 성공",
                examples={
                    "application/json": {
                        "nonce": "a1b2c3d4e5f6g7h8i9j0"
                    }
                }
            ),
            400: openapi.Response(
                description="잘못된 요청",
                examples={
                    "application/json": {
                        "error": "유효하지 않은 입력값입니다."
                    }
                }
            )
        }
    )
    def post(self, request):
        user_id = request.data.get('user_id')
        ticket_id = request.data.get('ticket_id')
        gate_id = request.data.get('gate_id')

        # 필수값 검증
        if not user_id or not ticket_id or not gate_id:
            return Response({"error": "user_id, ticket_id, gate_id가 모두 필요합니다."}, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            User.objects.get(user_id=user_id)
        except User.DoesNotExist:
            return Response({"error": "존재하지 않는 사용자입니다."}, status=status.HTTP_404_NOT_FOUND)
        
        try:
            ticket = Ticket.objects.get(ticket_id=ticket_id)
        except Ticket.DoesNotExist:
            return Response({"error": "존재하지 않는 티켓입니다."}, status=status.HTTP_404_NOT_FOUND)
        
        try:
            TicketOwnership.objects.get(ticket=ticket,user__user_id=user_id)
        except TicketOwnership.DoesNotExist:
            return Response({"error": "해당 티켓에 대한 티켓 소유권이 없습니다."}, status=status.HTTP_403_FORBIDDEN)
        return Response({
            "nonce": generate_nonce()
        }, status=status.HTTP_200_OK)

################## 결제 PG사 연결 #######################
from dataclasses import dataclass, asdict
import portone_server_sdk as portone

portone_client = portone.PaymentClient(secret=os.environ["V2_API_SECRET"])

@dataclass
class PaymentTarget:
    payment_number: str # 주문번호
    name: str # 주문명
    price: int
    currency: portone.common.Currency # 화폐


class TicketPaymentTargetView(views.APIView):
    # permission_classes = [IsAuthenticated]
    """
    결제 대상 정보 요청 API (티켓 예매)
    
    - 결제 전 호출됨. 결제 후에는 티켓발행API 호출
    - 양도 이행 시 TicketPaymentTargetView 대신 TransferPaymentTargetView 이용
    """
    @swagger_auto_schema(
        request_body=TicketPaymentTargetSerializer
    )
    def post(self, request):
        serializer = TicketPaymentTargetSerializer(data=request.data)
        
        # 입력값 검증
        if not serializer.is_valid():
            return Response({
                "error": "유효하지 않은 입력값입니다.",
                "details": serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        
        data = serializer.validated_data

        try:
            user = data['user']
            seat = data['seat']
            session = data['performance_session']
        except KeyError as e:
            return Response({
                "error": f"필수 데이터 누락: {str(e)}"
            }, status=status.HTTP_400_BAD_REQUEST)

        # name 구하기
        performance_title = session.performance.title
        seat_zone = seat.seat_zone
        seat_number = seat.seat_number
        payment_name = f'[티켓] {performance_title} - {seat_zone}구역 {seat_number}'
        
        # 나머지 정보 구하기
        payment_number = generate_payment_number() # 주문번호
        price = seat.seat_pricing.price
        currency = "KRW"
        
        # 반환
        payment_target = PaymentTarget(payment_number, payment_name, price, currency)
        return Response(asdict(payment_target), status=status.HTTP_200_OK)

def generate_payment_number():
    timestamp = datetime.now().strftime('%y%m%d%H%M%S')
    random_part = ''.join(random.choices('ABCDEFGHJKLMNPQRSTUVWXYZ', k=8)) # 혼동되기 쉬운 I, O 제외
    payment_number = timestamp + random_part
    return payment_number


def sync_payment(payment_number):
    try:
        payment = Payment.objects.get(payment_number=payment_number)
    except Payment.DoesNotExist:
        payment = Payment.objects.create(
            payment_number = payment_number,
            status='in_progress'
        )
    
    try:
        actual_payment = portone_client.get_payment(payment_id=payment_number)
    except portone.payment.GetPaymentError:
        return None
    
    if isinstance(actual_payment, portone.payment.PaidPayment):
        is_verified, custom_data = verify_payment(actual_payment)
        if not is_verified:
            print("결제 검증 실패")
            return None
        
        # 구매번호 제외 나머지 결제 정보 업데이트
        payment.price = custom_data["price"]
        payment.paid_at = actual_payment.paid_at
        payment.method = get_payment_method(actual_payment)
        # 상태 업데이트
        if payment.status == "completed":
            return payment
        payment.status = "completed"
        payment.save()
        
        print("결제 성공")
        # print("actual_payment: ", actual_payment)
    else:
        return None
    return payment


def verify_payment(actual_payment):
    # if actual_payment.channel.type != "LIVE": # 테스트 연결이라 "TEST"
    #     return False
    if actual_payment.custom_data is None:
        return False, None
    custom_data = json.loads(actual_payment.custom_data)
    
    required_keys = ["name", "price", "currency"]
    if not all(key in custom_data for key in required_keys):
        return False, None
    is_verified = (
        actual_payment.order_name == custom_data["name"]
        and actual_payment.amount.total == custom_data["price"]
        and actual_payment.currency == custom_data["currency"]
    )
    return is_verified, custom_data


def get_payment_method(actual_payment):
    method = actual_payment.method
    
    # method_info 구하기
    if hasattr(method, 'provider'):  # PaymentMethodEasyPay
        method_info = {
            'type': 'easy_pay',
            'provider': method.provider,  # 'NAVERPAY'
            'card_issuer': method.easy_pay_method.card.issuer if hasattr(method.easy_pay_method, 'card') else None # 'SHINHAN_CARD'
        }
    elif hasattr(method, 'card'):  # PaymentMethodCard
        method_info = {
            'type': 'card',
            'provider': None,
            'card_issuer': method.card.issuer  # 'SHINHAN_CARD'
        }
    else:
        return None # 가상계좌 등은 아직 구현 X
    
    # DB에 저장할 문자열로 가공
    easy_pay_provider = method_info['provider']
    card_issuer = method_info['card_issuer']
    if easy_pay_provider:
        if card_issuer != None:
            return f'{easy_pay_provider} ({card_issuer})'
        else:
            return easy_pay_provider
    else:
        return card_issuer