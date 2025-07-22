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
app_name = 'transfer'

urlpatterns = [
    path('ticket-list/', TransferTicketList.as_view(), name='public-transfer-ticket-list'),
    path('ticket-detail/<int:transfer_ticket_id>/', TransferTicketDetailView.as_view(), name='public-transfer-ticket-detail'),
   
    path('private-ticket-lookup/', PrivateTransferTicketLookupView.as_view(), name='private-transfer-ticket-lookup'),
    
    path('unique-code-lookup/', TransferTicketUniqueCodeLookupView.as_view(), name='unique-code-lookup'),
    path('unique-code-regeneration/', TransferTicketUniqueCodeRegeneratorView.as_view(), name='unique-code-regeneration'),
    
    path('my-ticket-list/registered/', MyRegisteredTransferTicketView.as_view(), name='my-registered-transfer-tickets'),
    path('my-ticket-list/transferable/', MyTransferableTicketView.as_view(), name='my-transferable-tickets'),

    path('identity-verification-record/', IdentityVerificationRecordView.as_view(), name='identity-verification-record'),

    path('transfer-ticket-register/', TransferTicketRegisterView.as_view(), name='transfer-ticket-register'),
    path('transfer-ticket-cancel/', TransferTicketCancelView.as_view(), name='transfer-ticket-cancel'),
    path('transfer-ticket-toggle-public/', TransferTicketTogglePublicView.as_view(), name='transfer-ticket-toggle-public'),
    
    path('transfer-process/', TransferTicketProcessView.as_view(), name='transfer-ticket-process'),
    
    # Swagger UI 경로 추가
    path('swagger/', schema_view.with_ui('swagger', cache_timeout=0), name='schema-swagger-ui'),

    # (선택) ReDoc UI 경로도 추가 가능
    path('redoc/', schema_view.with_ui('redoc', cache_timeout=0), name='schema-redoc'),
]