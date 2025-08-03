"""
ASGI config for weticket project.

It exposes the ASGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/5.2/howto/deployment/asgi/
"""

import os

from django.core.asgi import get_asgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'weticket.settings')

django_asgi_app = get_asgi_application()
# application = get_asgi_application()

from channels.routing import ProtocolTypeRouter, URLRouter
from channels.auth import AuthMiddlewareStack
from channels.security.websocket import AllowedHostsOriginValidator

from django.urls import path, re_path
from ticket import consumers
websocket_urlpatterns = [
   re_path('ws/gate/(?P<gate_id>\w+)/', consumers.GateConsumer.as_asgi()),
#    path('ws/gate/<str:gate_id>/', consumers.GateConsumer.as_asgi()),
]
application = ProtocolTypeRouter({
    "http": django_asgi_app,
    "websocket": 
    # "websocket": AllowedHostsOriginValidator(
        AuthMiddlewareStack(
            URLRouter(websocket_urlpatterns)
        # )
    ),
})