import os
from .base import *  # noqa

DEBUG = True
ALLOWED_HOSTS=['13.236.171.188', '127.0.0.1', 'localhost']
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.mysql',
        'NAME': 'we_ticket_db',
        'USER': 'admin',
        'PASSWORD': '1emdRkwl',
        'HOST': 'we-ticket.cx20migs4fln.ap-southeast-2.rds.amazonaws.com',
        'PORT': '3306',
        'OPTIONS':{ 
            'charset': 'utf8mb4'
        }
    }
}
STATIC_ROOT = os.path.join(BASE_DIR, 'staticfiles')
SWAGGER_SETTINGS = {
   'USE_SESSION_AUTH': False
}