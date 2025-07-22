import os
from dotenv import load_dotenv

load_dotenv()
from .base import *  # noqa

DEBUG = True
ALLOWED_HOSTS=['13.236.171.188', 'localhost', '127.0.0.1']
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.mysql',
        'NAME': 'we_ticket_db',
        'USER': 'root',
        'PASSWORD': '10021002',
        'HOST': 'localhost',
        'PORT': '3306',
        'OPTIONS': {
            'charset': 'utf8mb4',
        },
    }
}

STATIC_ROOT = os.path.join(BASE_DIR, 'staticfiles')

SWAGGER_SETTINGS = {
   'USE_SESSION_AUTH': False
}