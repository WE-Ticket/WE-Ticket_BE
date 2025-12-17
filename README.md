# 🎫 WE-Ticket: 암표 근절을 위한 DID 및 NFT 기반 티켓팅 시스템

> DID로 개인정보 노출 없이 1초 간편 입장을!
> 
> NFT로 티켓 소유권의 신뢰성을!
> 
> 공연 티켓 전 과정(예매, 발급, 소유권 관리, 양도, 입장)을 DID와 NFT로 재설계한 새로운 티켓팅 시스템, WE-Ticket
> 
<img width="1000" alt="Image" src="https://github.com/user-attachments/assets/6dd2ba3e-2951-4a49-a904-de103b01237d" />


## **🧩 Tech Stack**

---

| 카테고리 | 기술 스택 |
| --- | --- |
| Language | **Python** 3.9 |
| Framework | **Django** 4.2.23, **Django REST Framework** |
| API Doc | OpenAPI (drf-yasg) |
| Database | **MySQL** |
| Cache / Message Broker | **Redis** |
| Auth | JWT (djangorestframework-simplejwt) |
| Blockchain | Web3 |
| Background Task | Django-Q |
| Deployment / Cloud | **AWS (EC2, RDS)** |
| CI/CD | **GitHub Actions** |
| Payment Integration | PortOne (portone-server-sdk) |

※ 자세한 내용은 `Weticket/requirements.txt` 참고

## **📁 Folder Structure**

---

```
WE-Ticket_BE
├── .github/workflows/deploy.yml  # CI/CD 자동 배포
├── config/scripts/deploy.sh      # 배포 스크립트
│
├── Weticket/                     # 소스코드
│   ├── performance/              # 예매 시스템(공연 관련)
│   ├── report/                   # 양도 시스템(후속 처리) (추후 개발 예정)
│   ├── ticket/                   # 예매 시스템(티켓 관련), 입장 시스템
│   ├── transfer/                 # 양도 시스템
│   ├── user/                     # 인증 시스템
│   ├── weticket/                 # Django project configuration
│   ├── manage.py
│   ├── requirements.txt
│   └── run_expire_tickets.sh     # 공연일 이후 티켓 만료 처리 스크립트
│
├── .env                          # 환경 변수 (git에 포함되지 않음, 수동 생성 필요)
├── Dockerfile.prod
└── docker-compose.prod.yml
```

## **🔧 How to install**

---

1. 깃허브 Repository 클론, `develop` 브랜치로 이동
    
    ```
    git clone https://github.com/WE-Ticket/WE-Ticket_BE.git
    git checkout develop
    ```
    
2. 프로젝트 최상위 디렉토리에 `.env` 파일 생성
    
    ```
    # --- [로컬 개발환경에서만] ---
    DEBUG=True
    
    # --- [Django 환경 설정] ---
    DJANGO_SECRET_KEY= # Django의 암호화 키. 세션, 쿠키, 비밀번호 해싱에 사용 (50자 이상의 랜덤 문자열 권장)
    DJANGO_ALLOWED_HOSTS= # Django가 응답할 호스트 목록. 개발 시에는 localhost 포함 필요
    
    # --- [Database 설정: AWS RDS] ---
    DATABASE_DB=
    DATABASE_NAME=
    DATABASE_USER=
    DATABASE_PASSWORD=
    DATABASE_HOST=
    DATABASE_PORT=
    
    # --- [Blockchain 설정] ---
    PRIVATE_KEY=
    CHAIN_URL=
    NFT_CONTRACT_ADDRESS=
    TO_ADDRESS=
    BACKEND_URL=
    BLOCKCHAIN_RPC_URL=
    
    # --- [자체 DID 관련] ---
    SERVER_PRIVATE_KEY=
    DID_CONTRACT_ADDRESS=
    
    # --- [Redis 관련] ---
    REDIS_HOST=redis
    REDIS_PORT=6379
    
    # --- [기타] ---
    PIP_ROOT_USER_ACTION=ignore # docker 빌드 에러 해결
    CI_SECRET_KEY= # 충분히 긴 임의의 문자열
    V2_API_SECRET= # 결제 PG사 연결
    ```
    
3. Docker Desktop 설치
    
    [https://docs.docker.com/get-started/get-docker/](https://docs.docker.com/get-started/get-docker/)


## **🐳 How to start**

---

1. 로컬에서 Docker Desktop 실행 (*필수)
2. Docker로 로컬 서버 실행
    
    ```
    docker-compose -f docker-compose.prod.yml up
    ```


## **🧪 How to test**

---

### API 명세 확인 및 테스트 (Swagger)

1. 브라우저에서 [http://localhost:8000/swagger/](http://localhost:8000/swagger/) 접속
2. swagger에 JWT 인증
    1. 로그인 API에서 로그인 (`[POST] /users/login/`) → `access_token_값` 반환
    2. 페이지 우측 상단의 `authorize` 버튼 클릭
    3. `Bearer` `access_token_값` 입력 (Bearer 없이 토큰 값만 입력 시 오류 발생)
        
        <img width="400" alt="Image" src="https://github.com/user-attachments/assets/3bdc7e86-98be-4f1e-9e7e-81a6f4ff76ec" />
        

### DB 접속

1. 브라우저에서 [http://localhost:8000/admin/](http://localhost:8000/admin/) 접속
2. Django admin 계정으로 로그인 (최초 1회 계정 생성 필요)
3. GUI로 데이터베이스 확인 가능
