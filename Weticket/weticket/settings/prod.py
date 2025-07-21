import os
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

# 블록체인 관련 변수들도 직접 설정
SEPOLIA_URL = "https://eth-sepolia.g.alchemy.com/v2/EvA6ZxEUFnQR-I7qRwO5wPY7OaAYQXun"
NFT_CONTRACT_ADDRESS =0x29800BEaDC244A046494938cc01951209dB5f3Bf
TO_ADDRESS =0x29800BEaDC244A046494938cc01951209dB5f3Bf