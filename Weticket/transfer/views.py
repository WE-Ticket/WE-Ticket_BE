from django.shortcuts import render, get_object_or_404
from rest_framework import views, status
from rest_framework.response import Response
from .serializers import *
from .models import *
from django.utils import timezone
from django.db.models import Exists, OuterRef, F
from rest_framework.pagination import PageNumberPagination
from datetime import timedelta
import string
import random
from django.utils.dateparse import parse_date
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
        
        queryset = TransferTicket.objects.filter(
            is_public_transfer=True,
            transfer_status='pending'
        ).annotate(
            performance_id=F('nft_ticket__performance_session__performance')
        )
        
        if performance_id:
            queryset = queryset.filter(performance_id=performance_id)

        paginator = self.pagination_class()
        page = paginator.paginate_queryset(queryset, request)
        serializer = self.serializer_class(page, many=True)
        return paginator.get_paginated_response(serializer.data)
    
class TransferTicketDetailView(views.APIView):
    """
    공개 티켓 세부 정보 조회
    """
    def get(self, request, transfer_ticket_id, format=None):
        transfer_ticket = get_object_or_404(TransferTicket, transfer_ticket_id=transfer_ticket_id)
        
        # 양도 티켓이 있지만, 비공개 티켓이거나 양도 불가능하면 403_FORBIDDEN 반환
        if not transfer_ticket.is_public_transfer or transfer_ticket.transfer_status != 'pending':
            return Response(
                {
                    'error': 'Transfer not available ' + ('(private)' if not transfer_ticket.is_public_transfer else '(status is not pending)'),
                    'is_public_transfer': transfer_ticket.is_public_transfer,
                    'transfer_status': transfer_ticket.transfer_status if transfer_ticket.is_public_transfer else '' # 혹시 몰라서 비공개 티켓은 status 노출 안 되게
                },
                status=status.HTTP_403_FORBIDDEN
            )
        
        serializer = TransferTicketDetailSerializer(transfer_ticket)
        data = serializer.data
        
        return Response(data, status=status.HTTP_200_OK)

class PrivateTransferTicketDetailView(views.APIView):
    """
    고유번호로 비공개 티켓 세부 정보 조회
    """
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
            
        serializer = TransferTicketDetailSerializer(transfer_ticket)
        data = serializer.data
        data['code_created_datetime'] = created_datetime
        data['code_expiry_datetime'] = expiry_datetime
        
        return Response(data, status=status.HTTP_200_OK)
    
class TransferTicketUniqueCodeLookupView(views.APIView):
    """
    고유번호 조회
    """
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
    """
    고유번호 재발급
    """
    def post(self, request, format=None):
        transfer_ticket_id = request.data.get('transfer_ticket_id')
        new_unique_code_data = generate_unique_code(transfer_ticket_id)
        
        serializer = TransferTicketUniqueCodeSerializer(new_unique_code_data)
        data = serializer.data
        return Response(data, status=status.HTTP_200_OK)
        

class MyRegisteredTransferTicketView(views.APIView):
    """
    양도 등록한 내 티켓 리스트 조회 (기간 필터)
    """
    def post(self, request, format=None):
        user_id = request.data.get('user_id')
        start_date = request.data.get('start_date')
        end_date = request.data.get('end_date')
        
        now = timezone.now()
        transfer_tickets = TransferTicket.objects.filter(
            nft_ticket__user = user_id
        )
        
        # 기간 입력된 경우 추가 필터링
        if start_date:
            transfer_tickets = transfer_tickets.filter(nft_ticket__performance_session__session_datetime__gte=parse_date(start_date))
        if end_date:
            transfer_tickets = transfer_tickets.filter(nft_ticket__performance_session__session_datetime__lte=parse_date(end_date))
        
        serializer = MyRegisteredTransferTicketSerializer(transfer_tickets, many=True)
        return Response(serializer.data)
    
class MyTransferableTicketView(views.APIView):
    """
    양도 가능한 내 티켓 리스트 조회 (기간 필터)
    """
    
    def post(self, request, format=None):
        user_id = request.data.get('user_id')
        start_date = request.data.get('start_date')
        end_date = request.data.get('end_date')
        
        now = timezone.now()
        tickets = Ticket.objects.filter(
            user = user_id,
            transferticket__isnull=True,
            performance_session__session_datetime__gte = now
        )
        
        # 기간 입력된 경우 추가 필터링
        if start_date:
            tickets = tickets.filter(performance_session__session_datetime__gte=parse_date(start_date))
        if end_date:
            tickets = tickets.filter(performance_session__session_datetime__lte=parse_date(end_date))
        
        serializer = MyTransferableTicketSerializer(tickets, many=True)
        return Response(serializer.data)