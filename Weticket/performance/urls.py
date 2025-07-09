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
app_name = 'performance'

urlpatterns = [
   path('hot/', HotPerformanceList.as_view(), name='hot-performance-list'),
   path('available/', AvailablePerformanceList.as_view(), name='available-performance-list'),
   path('list/', PerformanceList.as_view(), name='performance-list'),
   path('<int:performance_id>/', PerformanceDetailView.as_view(), name='performance-detail'),
<<<<<<< HEAD

=======
   
>>>>>>> feat/model-implementation
   # Swagger UI 경로 추가
   path('swagger/', schema_view.with_ui('swagger', cache_timeout=0), name='schema-swagger-ui'),
   # (선택) ReDoc UI 경로도 추가 가능
   path('redoc/', schema_view.with_ui('redoc', cache_timeout=0), name='schema-redoc'),
]