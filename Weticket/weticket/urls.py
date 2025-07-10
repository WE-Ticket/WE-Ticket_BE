"""
URL configuration for weticket project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path
from django.urls import include

urlpatterns = [
    path('admin/', admin.site.urls),
    # 공연 관련 URL
    path('api/performances/', include('performance.urls')),
    # 사용자 관련 URL
    path('api/users/', include('user.urls')),
    # 티켓 관련 URL
    path('api/tickets/', include('ticket.urls')),
    # 양도 관련 URL
    path('api/transfers/', include('transfer.urls')),
    # 신고 관련 URL
    path('api/reports/', include('report.urls')),
]
