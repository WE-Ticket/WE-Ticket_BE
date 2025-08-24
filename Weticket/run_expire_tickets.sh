#!/bin/bash

# 프로젝트 루트 이동
cd /home/ubuntu/srv/ubuntu/Weticket || exit

# 가상환경 활성화
source venv/bin/activate

# Django 환경 변수 설정
export DJANGO_SETTINGS_MODULE=weticket.settings.prod

# expire_tickets 실행 및 로그 저장
echo "[INFO] expire_tickets 실행"
python manage.py expire_tickets >> logs/expire_tickets.log 2>&1

echo "[INFO] 완료"