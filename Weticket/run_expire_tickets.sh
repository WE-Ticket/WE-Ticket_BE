#!/bin/bash

# 프로젝트 루트 이동
cd /home/ubuntu/srv/ubuntu/Weticket || exit

# 가상환경 활성화
if [ -f "venv/bin/activate" ]; then
    . venv/bin/activate
else
    echo "[ERROR] 가상환경이 존재하지 않습니다."
    exit 1
fi

# 프로젝트 루트 이동
cd /home/ubuntu/srv/ubuntu/Weticket || exit

# pip 업그레이드
python -m pip install --upgrade pip

# requirements 설치
python -m pip install -r requirements.txt
# Django 환경 변수 설정
export DJANGO_SETTINGS_MODULE=weticket.settings.prod
export PYTHONPATH=$(pwd)

# expire_tickets 실행 및 로그 저장
echo "[INFO] expire_tickets 실행"
$(which python) manage.py expire_tickets

echo "[INFO] 완료"