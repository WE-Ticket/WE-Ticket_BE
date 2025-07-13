from django.shortcuts import render, get_object_or_404
from rest_framework import views, status
from rest_framework.response import Response
from .serializers import *
from .models import *
from django.utils import timezone
from django.db.models import Exists, OuterRef, F
from rest_framework.pagination import PageNumberPagination
from datetime import timedelta
# Create your views here.
class TransferTicketListPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = 'page_size'
    max_page_size = 20
    
class TransferTicketList(views.APIView):
    """
    양도 가능한 공개 티켓 전체 리스트 반환 (공연 필터 가능)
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
    양도 가능한 공개 티켓 세부 정보 조회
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
    양도 가능한 비공개 티켓 세부 정보 조회
    """
    def post(self, request, format=None):
        temp_unique_code = request.data.get('temp_unique_code')
        unique_code_data = get_object_or_404(TransferTicketUniqueCode, temp_unique_code=temp_unique_code)
        transfer_ticket = unique_code_data.transfer_ticket
        
        created_datetime = unique_code_data.created_datetime
        expiry_time = created_datetime + timedelta(hours=24)
        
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
        if timezone.now() > expiry_time or unique_code_data.is_replaced_by_new_code:
            return Response(
                {
                    'error': 'Unique code has expired ' + ('(timeover)' if timezone.now() > expiry_time else '(replaced by new code)'),
                    'expiry_time': expiry_time,
                    'replaced_by_new_code': unique_code_data.is_replaced_by_new_code
                },
                status=status.HTTP_410_GONE
            )
            
        serializer = TransferTicketDetailSerializer(transfer_ticket)
        data = serializer.data
        data['created_datetime'] = created_datetime
        data['expiry_time'] = expiry_time
        
        return Response(data, status=status.HTTP_200_OK)