from django.shortcuts import render, get_object_or_404
from rest_framework import views, status
from rest_framework.response import Response
from .serializers import *
from .models import *
from django.utils import timezone
from django.db.models import Exists, OuterRef
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
# Create your views here.
class HotPerformanceList(views.APIView):
    """
    핫한 공연 목록을 반환하는 API 뷰
    """
    def get(self, request, format=None):
        """
        가장 핫한 3개의 공연 목록을 반환
        """
        now = timezone.now()
        has_available_seats = Seat.objects.filter(
            seat_pricing__performance=OuterRef('pk'),
            reservation_status='available'
        )

        hot_performances = Performance.objects.annotate(
            has_available=Exists(has_available_seats)
        ).filter(
            is_hot=True,
            end_date__gte=now.date(),
            has_available=True
        ).order_by('-ticket_open_datetime')[:3]

        serializer = PerformanceSerializer(hot_performances, many=True)
        return Response(serializer.data)

class AvailablePerformanceList(views.APIView):
    """
    현재 예매 가능한 공연 5개를 반환
    """

    def get(self, request, format=None):
        now = timezone.now()
        has_available_seats = Seat.objects.filter(
            seat_pricing__performance=OuterRef('pk'),
            reservation_status='available'
        )

        performances = Performance.objects.annotate(
            has_available=Exists(has_available_seats)
        ).filter(
            ticket_open_datetime__lte=now,
            end_date__gte=now.date(),
            has_available=True
        ).order_by('start_date')[:5]

        serializer = AvailablePerformanceSerializer(performances, many=True)
        return Response(serializer.data)
    
class PerformanceListPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = 'page_size'
    max_page_size = 20

class PerformanceList(views.APIView):
    """
    전체 공연 목록 조회
    """
    pagination_class = PerformanceListPagination
    serializer_class = PerformanceListItemSerializer

    def get(self, request, format=None):
        genre = request.query_params.get('genre', None)
        now = timezone.now()

        queryset = Performance.objects.annotate(
        ).filter(
            end_date__gte=now.date(),
        ).order_by('start_date')

        if genre:
            queryset = queryset.filter(genre=genre)

        paginator = self.pagination_class()
        page = paginator.paginate_queryset(queryset, request)
        serializer = self.serializer_class(page, many=True)
        return paginator.get_paginated_response(serializer.data)

class PerformanceDetailView(views.APIView):
    """
    세부 공연 정보 조회
    """
    def get(self, request, performance_id, format=None):
        performance = get_object_or_404(Performance, performance_id=performance_id)

        now = timezone.now()
        is_available = (
            performance.ticket_open_datetime <= now and
            performance.end_date >= now.date() and
            Seat.objects.filter(
                seat_pricing__performance=performance,
                reservation_status='available'
            ).exists()
        )

        serializer = PerformanceDetailSerializer(performance)
        data = serializer.data
        data['is_available'] = is_available

        return Response(data, status=status.HTTP_200_OK)