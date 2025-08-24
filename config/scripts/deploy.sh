#!/bin/bash

# Docker 설치 여부 확인, 없으면 설치
if ! type docker > /dev/null
then
  echo "docker does not exist"
  echo "Start installing docker"
  sudo apt-get update
  sudo apt install -y apt-transport-https ca-certificates curl software-properties-common
  curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo apt-key add -
  sudo add-apt-repository "deb [arch=amd64] https://download.docker.com/linux/ubuntu $(lsb_release -cs) stable"
  sudo apt update
  apt-cache policy docker-ce
  sudo apt install -y docker-ce
fi

# Docker Compose 설치 여부 확인, 없으면 설치
if ! type docker-compose > /dev/null
then
  echo "docker-compose does not exist"
  echo "Start installing docker-compose"
  sudo curl -L "https://github.com/docker/compose/releases/download/1.27.3/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
  sudo chmod +x /usr/local/bin/docker-compose
fi

# 기존 orphan 컨테이너 정리 
echo "stop and remove old containers (with orphans)"
sudo docker-compose -f /home/ubuntu/srv/ubuntu/docker-compose.prod.yml down --remove-orphans
sudo docker rm -f web || true # compose 통하지 않고 직접 run한 web 컨테이너도 삭제

# Docker Compose로 서버 빌드 및 실행
echo "start docker-compose up: ubuntu"
sudo docker-compose -f /home/ubuntu/srv/ubuntu/docker-compose.prod.yml up --build -d

#  코드 배포 (rsync) - venv 제외
rsync -av --delete \
    --exclude 'Weticket/venv/' \
    --exclude 'newvenv/' \
    --exclude 'Weticket/logs/venv/' \
    ./ user@server:/home/ubuntu/srv/ubuntu/Weticket/

#  run_expire_tickets.sh 실행 권한 적용
chmod +x /home/ubuntu/srv/ubuntu/Weticket/run_expire_tickets.sh
echo "[INFO] run_expire_tickets.sh 실행 권한 적용 완료"

# 가상환경 생성/패키지 설치
VENV_DIR="/home/ubuntu/srv/ubuntu/Weticket/venv"
cd /home/ubuntu/srv/ubuntu/Weticket || exit

if [ ! -d "$VENV_DIR" ]; then
    python3 -m venv "$VENV_DIR"
    echo "[INFO] 가상환경 생성 완료"
fi
source "$VENV_DIR/bin/activate"

pip install --upgrade pip

if ! python -m pip show django > /dev/null 2>&1; then
    pip install django
    echo "[INFO] Django 설치 완료"
fi

if ! python -m pip show pytz > /dev/null 2>&1; then
    pip install pytz
    echo "[INFO] pytz 설치 완료"
fi

# cron 등록
(crontab -l 2>/dev/null \
  | grep -v 'run_expire_tickets.sh' \
  | grep -v 'clear_cache.sh'; \
 echo "*/5 * * * * /home/ubuntu/srv/ubuntu/Weticket/run_expire_tickets.sh >> /home/ubuntu/srv/ubuntu/Weticket/cron.log 2>&1"; \
 echo "*/30 * * * * /usr/local/bin/clear_cache.sh") | crontab -

echo "[INFO] cron 등록 완료: run_expire_tickets.sh (5분마다), clear_cache.sh (30분마다)"