from django.shortcuts import render, get_object_or_404
from rest_framework import views, status
from rest_framework.response import Response
from .serializers import *
from .models import *
from django.utils import timezone
from django.db.models import Exists, OuterRef, F
from rest_framework.pagination import PageNumberPagination
# Create your views here.
class TransferTicketListPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = 'page_size'
    max_page_size = 20
    
class TransferTicketList(views.APIView):
    """
    양도 가능한 티켓 전체 리스트 반환 (공연 필터 가능)
    """
    pagination_class = TransferTicketListPagination
    serializer_class = TransferTicketListItemSerializer
    
    def get(self, request, format=None):
        performance_id = request.query_params.get('performance_id', None)
        
        queryset = TransferTicket.objects.filter(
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
