#!/bin/bash

# 프로젝트 루트 이동
cd /home/ubuntu/srv/ubuntu/Weticket || exit

# 가상환경 경로
VENV_DIR="venv"

# 가상환경이 없으면 생성
if [ ! -d "$VENV_DIR" ]; then
    echo "[INFO] 가상환경이 존재하지 않아 생성합니다."
    python3 -m venv "$VENV_DIR"
fi

# 가상환경 활성화
source "$VENV_DIR/bin/activate"

# pip 최신화
pip install --upgrade pip

# Django 설치 여부 확인 후 없으면 설치
if ! python -m pip show django > /dev/null 2>&1; then
    echo "[INFO] Django가 설치되어 있지 않아 설치합니다."
    pip install django
else
    echo "[INFO] Django가 이미 설치되어 있습니다."
fi

# pytz 설치 여부 확인 후 없으면 설치
if ! python -m pip show pytz > /dev/null 2>&1; then
    echo "[INFO] pytz가 설치되어 있지 않아 설치합니다."
    pip install pytz
else
    echo "[INFO] pytz가 이미 설치되어 있습니다."
fi

# Django 환경 변수 설정
export DJANGO_SETTINGS_MODULE=weticket.settings.prod

# expire_tickets 실행 및 로그 저장
echo "[INFO] expire_tickets 실행"
python manage.py expire_tickets >> logs/expire_tickets.log 2>&1

echo "[INFO] 완료"