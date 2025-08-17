from django.urls import path
from rest_framework import permissions
from .views import *
from drf_yasg import openapi
from drf_yasg.views import get_schema_view
from rest_framework_simplejwt.views import TokenRefreshView

schema_view = get_schema_view(
   openapi.Info(
      title="API 문서",
      default_version='v1',
      description="API 설명",
   ),
   public=True,
   permission_classes=(permissions.AllowAny,),
)
app_name = 'user'

urlpatterns = [
   path('signup/', SignUpView.as_view(), name='signup'),
   path('login/', LoginView.as_view(), name='login'),
   path("logout/", LogoutView.as_view(), name="logout"),
   path('check-login-id/', CheckLoginIdDuplicateView.as_view(), name='check-login-id'),
   path('check-phone-number/', CheckPhoneDuplicateView.as_view(), name='check-phone-number'),
   path('account/delete/', DeleteAccountView.as_view(), name='delete-account'),

   # 아이디 찾기
    path('find-id/', FindIDView.as_view(), name='find-id'),
    path('verify-id/', VerifyIDView.as_view(), name='verify-id'),

    # 비밀번호 찾기 및 재설정
    path('find-password/', FindPasswordView.as_view(), name='find-password'),
    path('verify-password/', VerifyPasswordView.as_view(), name='verify-password'),
    path('reset-password/', ResetPasswordView.as_view(), name='reset-password'),

    path('vc-agreement/', UserAgreementView.as_view(), name='vc-agreement'),
      
   path('identity-verification-level/', IdentityVerificationLevelView.as_view(), name='identity-verification-level'),
   path('identity-verification-record/', IdentityVerificationRecordView.as_view(), name='identity-verification-record'),

   path("did/register/", RegisterDIDView.as_view()),
   path("token/refresh/", SingleSessionTokenRefreshView.as_view(), name='token-refresh'),
   path("did-auth/entry/", DIDAuthEntryView.as_view(), name='did-auth-entry'),

    # Swagger UI 경로 추가
    path('swagger/', schema_view.with_ui('swagger', cache_timeout=0), name='schema-swagger-ui'),

    # (선택) ReDoc UI 경로도 추가 가능
    path('redoc/', schema_view.with_ui('redoc', cache_timeout=0), name='schema-redoc'),

   # 1대1 문의
   path('inquiry/', InquiryView.as_view()),
]
