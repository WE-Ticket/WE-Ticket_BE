import os
#from dotenv import load_dotenv

#load_dotenv()
from .base import *  # noqa

DEBUG = True
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.mysql',
        'NAME': 'we_ticket_db',
        'USER':  'root',
        'PASSWORD': '10021002',
        'HOST': 'localhost',
        'PORT': '3306',
        'OPTIONS': {
            'charset': 'utf8mb4',
        },
    }
}
