from django.urls import path
from rest_framework import permissions
from .views import *
from drf_yasg import openapi
from drf_yasg.views import get_schema_view

schema_view = get_schema_view(
   openapi.Info(
      title="API 문서",
      default_version='v1',
      description="API 설명",
   ),
   public=True,
   permission_classes=(permissions.AllowAny,),
)
app_name = 'ticket'

urlpatterns = [
    path('performances/<int:performance_id>/schedule/', PerformanceScheduleView.as_view(), name='performance-schedule'),
    path('performance/<int:performance_id>/session/<int:performance_session_id>/seats/', PerformanceSeatDetailView.as_view(), name='performance-seat-detail'),

    path(
    'performance/<int:performance_id>/session/<int:performance_session_id>/zone/<str:seat_zone>/layout/',
    SeatZoneLayoutView.as_view(),
    name='seat-zone-layout'
   ),
   path('create/', TicketCreateView.as_view(), name='ticket-create'),
   path('mint-callback/', TicketMintCallbackView.as_view()),

   path('cancel/', TicketCancelView.as_view(), name='ticket-cancel'),

   path('my-page/', MyPageView.as_view(), name='my-page'),
   path('my-page/owned-ticket-list/', OwnedTicketListView.as_view(), name='my-owned-ticket-list'),
   path('my-page/payment-history/', PaymentHistoryView.as_view(), name='my-payment-history'),
   
   path('my-ticket-detail/', TicketDetailView.as_view(), name='my-ticket-detail'),

   # 입장
   path('verify-entry-by-nfc/', VerifyEntryByNFCView.as_view(), name='verify-entry-by-nfc'),
   path('manual/info/', ManualVerifyInfoView.as_view(), name='manual_verify_info'),
   path('manual/check/', ManualVerifyCheckView.as_view(), name='manual_verify_check'),
   path('gate-entry-start/', VerifyGateStartView.as_view()), # 입장 (CX 방법): 게이트 모니터 웹 트리거

   # 입장 (did auth 기반)
   path('entry-nonce/', EntryNonceView.as_view(), name='entry-nonce'),
   
    # Swagger UI 경로 추가
    path('swagger/', schema_view.with_ui('swagger', cache_timeout=0), name='schema-swagger-ui'),

    # (선택) ReDoc UI 경로도 추가 가능
    path('redoc/', schema_view.with_ui('redoc', cache_timeout=0), name='schema-redoc'),
    
    # 결제 PG사 연결
    path('api/item', PayView.as_view()),
    path('api/payment/complete', PayComView.as_view()),
    path('api/payment/webhook', PayHookView.as_view())
]