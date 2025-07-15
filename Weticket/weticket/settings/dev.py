import os
from .base import *  # noqa


DEBUG = True
ALLOWED_HOSTS=['13.236.171.188', '127.0.0.1', 'localhost']
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.mysql',
        'NAME': os.getenv('DATABASE_NAME', 'we_ticket_db'),
        'USER': os.getenv('DATABASE_USER', 'root'),
        'PASSWORD': os.getenv('DATABASE_PASSWORD', '10021002'),
        'HOST': os.getenv('DATABASE_HOST', 'localhost'),
        'PORT': os.getenv('DATABASE_PORT', '3306'),
        "OPTIONS": {
            "charset": "utf8mb4"
        },
    }
}