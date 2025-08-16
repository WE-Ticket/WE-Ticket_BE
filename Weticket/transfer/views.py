from django.shortcuts import render, get_object_or_404
from rest_framework import views, status
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from .serializers import *
from .models import *
from ticket.models import TicketOwnership, TicketOwnershipHistory
from user.models import User, UserVerificationAttempt
from django.utils import timezone
from django.db.models import Exists, OuterRef, F
from rest_framework.pagination import PageNumberPagination
from datetime import timedelta, datetime
import string
import random
from django.utils.dateparse import parse_date
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
from ticket.blockchain_service import transfer_ticket_process
import os
from dataclasses import dataclass, asdict
from ticket.views import portone_client, PaymentTarget, generate_payment_number, sync_payment

# Create your views here.
def create_unique_code():
    """16자리 대문자 알파벳 고유번호 생성"""
    while True:
        unique_code = ''.join(random.choices(string.ascii_uppercase, k=16))
        # 중복 확인
        if not TransferTicketUniqueCode.objects.filter(temp_unique_code=unique_code).exists():
            return unique_code

def generate_unique_code(transfer_ticket_id:int):
    """주어진 양도 티켓의 고유번호 발급"""
    # 기존 고유번호 있으면 비활성화
    old_unique_code_data = TransferTicketUniqueCode.objects.filter(
                transfer_ticket=transfer_ticket_id
                ).order_by('-created_datetime').first() # 가장 마지막에 생성된 데이터
    if old_unique_code_data:
        old_unique_code_data.is_replaced_by_new_code = True
        old_unique_code_data.save()
    
    # 새 고유번호 발급
    new_unique_code_data = TransferTicketUniqueCode.objects.create(
        transfer_ticket_id = int(transfer_ticket_id), # 이미 int지만 API output에서도 string 말고 int로 인식되도록 형변환
        temp_unique_code = create_unique_code()
    )
    new_unique_code_data.save()
    return new_unique_code_data

class TransferTicketListPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = 'page_size'
    max_page_size = 20
    
class TransferTicketList(views.APIView):
    """
    양도 가능한 공개 티켓 전체 리스트 (공연 필터 가능)
    """
    pagination_class = TransferTicketListPagination
    serializer_class = TransferTicketListItemSerializer
    
    def get(self, request, format=None):
        performance_id = request.query_params.get('performance_id', None)
        
        after_7days_from_today = datetime.today() + timedelta(days=7)
        print(after_7days_from_today)
        
        queryset = TransferTicket.objects.filter(
            is_public_transfer=True,
            transfer_status='pending',
            ticket__performance_session__session_datetime__gte= after_7days_from_today
        ).annotate(
            performance_id=F('ticket__performance_session__performance')
        )
        
        if performance_id:
            queryset = queryset.filter(performance_id=performance_id)

        paginator = self.pagination_class()
        page = paginator.paginate_queryset(queryset, request)
        serializer = self.serializer_class(page, many=True)
        return paginator.get_paginated_response(serializer.data)
    
class TransferTicketDetailView(views.APIView):
    """
    티켓 세부 정보 조회 (공개/비공개 모두)
    """
    def get(self, request, transfer_ticket_id, format=None):
        transfer_ticket = get_object_or_404(TransferTicket, transfer_ticket_id=transfer_ticket_id)
        
        # 양도 가능한 상태가 아니면 403_FORBIDDEN 반환
        if transfer_ticket.transfer_status != 'pending':
            return Response(
                {
                    'error': 'Transfer not available (status is not pending)',
                    'transfer_status': transfer_ticket.transfer_status
                },
                status=status.HTTP_403_FORBIDDEN
            )
        
        serializer = TransferTicketDetailSerializer(transfer_ticket)
        data = serializer.data
        
        return Response(data, status=status.HTTP_200_OK)

class PrivateTransferTicketLookupView(views.APIView):
    permission_classes = [IsAuthenticated]
    """
    고유번호로 비공개 양도 id 조회
    """
    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "temp_unique_code": openapi.Schema(type=openapi.TYPE_STRING),
            },
            required=["temp_unique_code"],
            example={"temp_unique_code":'AAAAAAAAAAAAAAAA'}
        )
    )
    def post(self, request, format=None):
        temp_unique_code = request.data.get('temp_unique_code')
        unique_code_data = get_object_or_404(TransferTicketUniqueCode, temp_unique_code=temp_unique_code)
        transfer_ticket = unique_code_data.transfer_ticket
        
        created_datetime = unique_code_data.created_datetime
        expiry_datetime = created_datetime + timedelta(hours=24)
        
        # 양도 티켓이 있지만, 공개 티켓이거나 양도 불가능하면 403_FORBIDDEN 반환
        if transfer_ticket.is_public_transfer or transfer_ticket.transfer_status != 'pending':
            return Response(
                {
                    'error': 'Transfer not available ' + ('(public)' if transfer_ticket.is_public_transfer else '(status is not pending)'),
                    'is_public_transfer': transfer_ticket.is_public_transfer,
                    'transfer_status': transfer_ticket.transfer_status
                },
                status=status.HTTP_403_FORBIDDEN
            )
        
        # 고유번호가 만료되거나, 재발급으로 대체된 기존 번호인 경우 410_GONE 반환
        if timezone.now() > expiry_datetime or unique_code_data.is_replaced_by_new_code:
            return Response(
                {
                    'error': 'Unique code has expired ' + ('(timeover)' if timezone.now() > expiry_datetime else '(replaced by new code)'),
                    'expiry_datetime': expiry_datetime,
                    'replaced_by_new_code': unique_code_data.is_replaced_by_new_code
                },
                status=status.HTTP_410_GONE
            )
        
        # 정상적으로 조회 (transfer_ticket_id 반환)
        return Response({"transfer_ticket_id": transfer_ticket.transfer_ticket_id}, status=status.HTTP_200_OK)
    
class TransferTicketUniqueCodeLookupView(views.APIView):
    permission_classes = [IsAuthenticated]
    """
    고유번호 조회
    """
    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "transfer_ticket_id": openapi.Schema(type=openapi.TYPE_INTEGER),
            },
            required=["transfer_ticket_id"],
            example={"transfer_ticket_id":1}
        )
    )
    def post(self, request, format=None):
        transfer_ticket_id = request.data.get('transfer_ticket_id')
        unique_code_data = TransferTicketUniqueCode.objects.filter(
            transfer_ticket=transfer_ticket_id
            ).order_by('-created_datetime').first() # 가장 마지막에 생성된 데이터
        
        # 고유번호 데이터 없으면 404_NOT_FOUND 반환
        if not unique_code_data:
            return Response(
                {'error': 'No unique code found for this transfer ticket', 'transfer_ticket_id': transfer_ticket_id},
                status=status.HTTP_404_NOT_FOUND
            )
        
        serializer = TransferTicketUniqueCodeSerializer(unique_code_data)
        data = serializer.data
                
        # 고유번호가 있지만, 사용 불가능한 경우 410_GONE 반환
        expiry_datetime = data['expiry_datetime']
        if timezone.now() > expiry_datetime or unique_code_data.is_replaced_by_new_code: # 만료됐거나, 재발급 과정 오류
            return Response(
                {
                    'error': 'Unique code has expired ' + ('(timeover)' if timezone.now() > expiry_datetime else '(replaced by new code)'),
                    'expiry_datetime': expiry_datetime,
                    'replaced_by_new_code': unique_code_data.is_replaced_by_new_code
                },
                status=status.HTTP_410_GONE
            )
            
        return Response(data, status=status.HTTP_200_OK)
    
class TransferTicketUniqueCodeRegeneratorView(views.APIView):
    permission_classes = [IsAuthenticated]
    """
    고유번호 재발급
    """
    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "transfer_ticket_id": openapi.Schema(type=openapi.TYPE_INTEGER),
            },
            required=["transfer_ticket_id"],
            example={"transfer_ticket_id":1}
        )
    )
    def post(self, request, format=None):
        transfer_ticket_id = request.data.get('transfer_ticket_id')
        new_unique_code_data = generate_unique_code(transfer_ticket_id) # generate 함수 안에서 기존 고유번호 비활성화까지 처리함.
        
        serializer = TransferTicketUniqueCodeSerializer(new_unique_code_data)
        data = serializer.data
        return Response(data, status=status.HTTP_200_OK)
        

class MyRegisteredTransferTicketView(views.APIView):
    permission_classes = [IsAuthenticated]
    """
    양도 등록한 내 티켓 리스트 조회 (기간 필터)
    """
    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "user_id": openapi.Schema(type=openapi.TYPE_INTEGER),
                "start_date": openapi.Schema(type=openapi.TYPE_STRING),
                "end_date": openapi.Schema(type=openapi.TYPE_STRING),
            },
            required=["user_id"],
            example={"user_id":1, "start_date":"2025-07-20", "end_date":None}
        )
    )
    def post(self, request, format=None):
        user_id = request.data.get('user_id')
        start_date = request.data.get('start_date')
        end_date = request.data.get('end_date')
        
        now = timezone.now()
        transfer_tickets = TransferTicket.objects.filter(
            from_user = user_id
        )
        
        # 기간 입력된 경우 추가 필터링
        if start_date:
            transfer_tickets = transfer_tickets.filter(ticket__performance_session__session_datetime__gte=parse_date(start_date))
        if end_date:
            transfer_tickets = transfer_tickets.filter(ticket__performance_session__session_datetime__lte=parse_date(end_date))
        
        serializer = MyRegisteredTransferTicketSerializer(transfer_tickets, many=True)
        return Response(serializer.data)
    
class MyTransferableTicketView(views.APIView):
    permission_classes = [IsAuthenticated]
    """
    양도 가능한 내 티켓 리스트 조회 (기간 필터)
    """
    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "user_id": openapi.Schema(type=openapi.TYPE_INTEGER),
                "start_date": openapi.Schema(type=openapi.TYPE_STRING),
                "end_date": openapi.Schema(type=openapi.TYPE_STRING),
            },
            required=["user_id"],
            example={"user_id":1, "start_date":"2025-07-20", "end_date":None}
        )
    )
    def post(self, request, format=None):
        user_id = request.data.get('user_id')
        start_date = request.data.get('start_date')
        end_date = request.data.get('end_date')
        
        now = timezone.now()
        ticket_ownerships = TicketOwnership.objects.filter(
            user = user_id,
            ticket__performance_session__session_datetime__gte = now
        )
        
        # 기간 입력된 경우 추가 필터링
        if start_date:
            ticket_ownerships = ticket_ownerships.filter(ticket__performance_session__session_datetime__gte=parse_date(start_date))
        if end_date:
            ticket_ownerships = ticket_ownerships.filter(ticket__performance_session__session_datetime__lte=parse_date(end_date))
        
        serializer = MyTransferableTicketSerializer(ticket_ownerships, many=True)

        return Response(serializer.data)

class TransferTicketRegisterView(views.APIView):
    permission_classes = [IsAuthenticated]
    """
    양도 등록 요청
    """
    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "user_id": openapi.Schema(type=openapi.TYPE_INTEGER),
                "ticket_id": openapi.Schema(type=openapi.TYPE_STRING),
                "is_public_transfer": openapi.Schema(type=openapi.TYPE_BOOLEAN),
                "transfer_ticket_price": openapi.Schema(type=openapi.TYPE_INTEGER),
            },
            required=["user_id", "ticket_id", "is_public_transfer"],
            example={
                "user_id": 3,
                "ticket_id": "1",
                "is_public_transfer": True,
                "transfer_ticket_price": None
            }
        )
    )
    def post(self, request, format=None):
        user_id = request.data.get('user_id')
        ticket_id = request.data.get('ticket_id')
        is_public_transfer = request.data.get('is_public_transfer')
        transfer_ticket_price = request.data.get('transfer_ticket_price')
    
        ticket_ownership = get_object_or_404(TicketOwnership, user=user_id, ticket=ticket_id)
        ticket = ticket_ownership.ticket
        
        if not transfer_ticket_price: # 양도 가격 입력X면 정가로 세팅
            transfer_ticket_price = ticket.seat.seat_pricing.price
        
        try:
            # 양도 등록된 적 있으면 (취소했다 재등록)
            transfer_ticket = TransferTicket.objects.get(ticket_ownership=ticket_ownership)
            transfer_ticket.transfer_status = 'pending' # cancelled → pending
            transfer_ticket.is_public_transfer = is_public_transfer
            transfer_ticket.transfer_ticket_price = transfer_ticket_price
            transfer_ticket.save()
        except TransferTicket.DoesNotExist:
            # 양도 등록된 적 없으면
            transfer_ticket = TransferTicket.objects.create(
                ticket = ticket,
                ticket_ownership = ticket_ownership,
                from_user = ticket_ownership.user,
                is_public_transfer = is_public_transfer,
                transfer_ticket_price = transfer_ticket_price
            )
        
        # 티켓 상태도 변경
        ticket_ownership.ticket_status = 'transferring'
        ticket_ownership.save()
        
        # 비공개 거래면 고유번호 발급
        if not is_public_transfer:
            new_unique_code_data = generate_unique_code(transfer_ticket.transfer_ticket_id)
        
        serializer = TransferTicketRegisterSerializer(transfer_ticket, context={
            'unique_code': new_unique_code_data.temp_unique_code if not is_public_transfer else None,
            'unique_code_created_datetime': new_unique_code_data.created_datetime if not is_public_transfer else None
            })
        data = serializer.data
    
        return Response(data, status=status.HTTP_201_CREATED)


class TransferTicketCancelView(views.APIView):
    permission_classes = [IsAuthenticated]
    """
    양도 취소 요청
    """
    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "transfer_ticket_id": openapi.Schema(type=openapi.TYPE_INTEGER),
            },
            required=["transfer_ticket_id"],
            example={"transfer_ticket_id":1}
        )
    )
    def post(self, request, format=None):
        transfer_ticket_id = request.data.get('transfer_ticket_id')
        transfer_ticket = get_object_or_404(TransferTicket, transfer_ticket_id=transfer_ticket_id)
        
        # 양도 진행중/완료/취소 상태면 403_FORBIDDEN 반환
        if transfer_ticket.transfer_status != 'pending':
            return Response(
                {
                    'error': 'Transfer cannot be cancelled',
                    'transfer_status': transfer_ticket.transfer_status
                },
                status=status.HTTP_403_FORBIDDEN
            )
        
        # 양도 취소 후 200_OK 반환
        transfer_ticket.transfer_status = 'cancelled'
        transfer_ticket.save()
        
        # 티켓 상태도 변경
        ticket_onwership = transfer_ticket.ticket_onwership
        ticket_onwership.ticket_status = 'pending'
        ticket_onwership.save()
        
        return Response(
            {
                'detail':'Transfer successfully cancelled',
                'transfer_ticket_id': transfer_ticket.transfer_ticket_id,
                'transfer_status': transfer_ticket.transfer_status
            },
            status=status.HTTP_200_OK
        )
    
class TransferTicketTogglePublicView(views.APIView):
    permission_classes = [IsAuthenticated]
    """
    양도 방식 변경 요청
    """
    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "transfer_ticket_id": openapi.Schema(type=openapi.TYPE_INTEGER),
            },
            required=["transfer_ticket_id"],
            example={"transfer_ticket_id":1}
        )
    )
    def post(self, request, format=None):
        transfer_ticket_id = request.data.get('transfer_ticket_id')
        transfer_ticket = get_object_or_404(TransferTicket, transfer_ticket_id=transfer_ticket_id)
        
        # 양도 진행중/완료/취소 상태면 403_FORBIDDEN 반환
        if transfer_ticket.transfer_status != 'pending':
            return Response(
                {
                    'error': 'Transfer method (public/private) cannot be changed',
                    'transfer_status': transfer_ticket.transfer_status
                },
                status=status.HTTP_403_FORBIDDEN
            )
        
        # 양도 방식 변경
        transfer_ticket.is_public_transfer = not transfer_ticket.is_public_transfer
        transfer_ticket.save()
        
        is_public_transfer = transfer_ticket.is_public_transfer
        # 공개 → 비공개면 고유번호 발급
        if not is_public_transfer:
            new_unique_code_data = generate_unique_code(transfer_ticket_id)
        # 비공개 → 공개면 고유번호 비활성화
        else:
            old_unique_code_data = TransferTicketUniqueCode.objects.filter(
                transfer_ticket=transfer_ticket_id
            ).order_by('-created_datetime').first() # 가장 마지막에 생성된 데이터
            if old_unique_code_data:
                old_unique_code_data.is_replaced_by_new_code = True
                old_unique_code_data.save()
        
        serializer = TransferTicketRegisterSerializer(transfer_ticket, context={
            'unique_code': new_unique_code_data.temp_unique_code if not is_public_transfer else None,
            'unique_code_created_datetime': new_unique_code_data.created_datetime if not is_public_transfer else None
            })
        data = serializer.data
        
        return Response(data, status=status.HTTP_200_OK)


class TransferTicketProcessView(views.APIView):
    permission_classes = [IsAuthenticated]
    """
    양도 이행 요청 API
    """
    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "transfer_ticket_id": openapi.Schema(type=openapi.TYPE_INTEGER),
                "buyer_user_id": openapi.Schema(type=openapi.TYPE_INTEGER),
                "payment_number": openapi.Schema(type=openapi.TYPE_STRING),
            },
            required=["transfer_ticket_id", "buyer_user_id", "payment_number"],
            example={"transfer_ticket_id":1, "buyer_user_id":1, "payment_number": "250817025955XDNRRRET"}
        )
    )
    def post(self, request, format=None):
        transfer_ticket_id = request.data.get('transfer_ticket_id')
        buyer_user_id = request.data.get('buyer_user_id')
        payment_number = request.data.get('payment_number')
        
        transfer_ticket = get_object_or_404(TransferTicket, transfer_ticket_id=transfer_ticket_id)
        ticket = transfer_ticket.ticket
        seller = transfer_ticket.from_user
        old_ticket_ownership = transfer_ticket.ticket_ownership
        
        buyer = get_object_or_404(User, user_id=buyer_user_id)

        # 결제 검증
        payment = sync_payment(payment_number)
        if payment is None:
            return Response({"error": "결제 동기화에 실패했습니다."}, status=status.HTTP_400_BAD_REQUEST)
        
        # DB 업데이트
        # 기존 티켓 소유권 비활성화
        old_ticket_history = TicketOwnershipHistory.objects.create(
            ticket=ticket,
            user=seller,
            payment_type='sell_transfer_ticket',
            payment = old_ticket_ownership.payment
        )
        old_ticket_ownership.delete()
        
        # 새 티켓 소유권 생성
        new_ticket_ownership = TicketOwnership.objects.create(
            ticket=ticket,
            user=buyer,
            payment_type='buy_transfer_ticket',
            payment=payment
        )
    
        # 양도 완료
        transfer_ticket.ticket_ownership = None
        transfer_ticket.to_user = buyer
        transfer_ticket.transfer_status = 'completed'
        transfer_ticket.finished_datetime = timezone.now()
        transfer_ticket.save()
        
        serializer = TransferTicketProcessSerializer(transfer_ticket)
        data = serializer.data
        return Response(data, status=status.HTTP_200_OK)


class TransferPaymentTargetView(views.APIView):
    permission_classes = [IsAuthenticated]
    """
    결제 대상 정보 요청 API (양도 이행)
    
    - 결제 전 호출됨. 결제 후에는 양도 이행 API 호출
    - 티켓 발행 시 TransferPaymentTargetView 대신 TicketPaymentTargetView 이용
    """
    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "transfer_ticket_id": openapi.Schema(type=openapi.TYPE_INTEGER),
                "buyer_user_id": openapi.Schema(type=openapi.TYPE_INTEGER),
            },
            required=["transfer_ticket_id", "buyer_user_id"],
            example={"transfer_ticket_id":1, "buyer_user_id":1}
        )
    )
    def post(self, request):
        transfer_ticket_id = request.data.get('transfer_ticket_id')
        buyer_user_id = request.data.get('buyer_user_id')
        transfer_ticket = get_object_or_404(TransferTicket, transfer_ticket_id=transfer_ticket_id)
        ticket = transfer_ticket.ticket
        seller = transfer_ticket.from_user
        
        buyer = get_object_or_404(User, user_id=buyer_user_id)
        
        # 입력값 검증: 데이터는 있으나 양도 불가능한 경우 403_FORBIDDEN 반환
        if transfer_ticket.transfer_status != "pending":
            return Response({"error": f"양도 상태 - {transfer_ticket.transfer_status}"}, status=status.HTTP_403_FORBIDDEN)
        if seller == buyer:
            return Response({"error": "구매자(양수자)는 판매자(양도자)와 달라야 함"}, status=status.HTTP_403_FORBIDDEN)
        if TicketOwnership.objects.filter(user=buyer, ticket__performance_session=ticket.performance_session).exists():
            return Response({"error": "1인 1티켓만 가능"}, status=status.HTTP_403_FORBIDDEN)
        
        session = ticket.performance_session
        seat = ticket.seat
        # name 구하기
        performance_title = session.performance.title
        seat_zone = seat.seat_zone
        seat_number = seat.seat_number
        payment_name = f'[양도] {performance_title} - {seat_zone}구역 {seat_number}'
        
        # 나머지 정보 구하기
        payment_number = generate_payment_number() # 주문번호
        price = transfer_ticket.transfer_ticket_price * 1.1 # 양수자 수수료 10%
        currency = "KRW"
        
        # 반환
        payment_target = PaymentTarget(payment_number, payment_name, price, currency)
        return Response(asdict(payment_target), status=status.HTTP_200_OK)