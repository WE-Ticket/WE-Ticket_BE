from django.shortcuts import render
from rest_framework import status, views
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from .serializers import *
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
from .models import *
from django.shortcuts import get_object_or_404
from datetime import datetime
import json
import base64
import requests
import hmac
import hashlib
from django.conf import settings
        
class CheckLoginIdDuplicateView(views.APIView):

    @swagger_auto_schema(
        manual_parameters=[
            openapi.Parameter(
                'login_id',
                openapi.IN_QUERY,
                description="중복 확인할 아이디",
                type=openapi.TYPE_STRING,
                required=True
            )
        ],
        responses={200: openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'is_duplicate': openapi.Schema(type=openapi.TYPE_BOOLEAN, description='중복 여부'),
            }
        ),
        400: 'login_id 파라미터 누락 에러'
        }
    )
    def get(self, request, format=None):
        login_id = request.query_params.get('login_id', None)
        if login_id is None:
            return Response({"error": "login_id 파라미터가 필요합니다."}, status=status.HTTP_400_BAD_REQUEST)

        is_duplicate = User.objects.filter(login_id=login_id).exists()
        return Response({"is_duplicate": is_duplicate}, status=status.HTTP_200_OK)
# Create your views here.
class SignUpView(views.APIView):

    @swagger_auto_schema(
    request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        properties={
            "full_name": openapi.Schema(type=openapi.TYPE_STRING),
            "login_id": openapi.Schema(type=openapi.TYPE_STRING),
            "phone_number": openapi.Schema(type=openapi.TYPE_STRING),
            "password": openapi.Schema(type=openapi.TYPE_STRING),
            "agreements": openapi.Schema(
                type=openapi.TYPE_ARRAY,
                items=openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    properties={
                        "term_type": openapi.Schema(type=openapi.TYPE_STRING),  # enum 삭제
                        "agreed": openapi.Schema(type=openapi.TYPE_BOOLEAN),
                        "agreed_at": openapi.Schema(type=openapi.TYPE_STRING, format="date"),
                    },
                    required=["term_type", "agreed", "agreedAt"]
                )
            )
        },
        required=["full_name", "login_id", "phone_number", "password", "agreements"],
    )
)
    def post(self, request):
        serializer = SignUpSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({"message": "회원가입 완료"}, status=status.HTTP_201_CREATED)
        error_messages = []
        for field, errors in serializer.errors.items():
            if isinstance(errors, (list, tuple)):
                error_messages.extend(errors)
            elif isinstance(errors, dict):
                for sub_errors in errors.values():
                    error_messages.extend(sub_errors)
        if not error_messages:
            error_messages = [str(serializer.errors)]

        return Response(
            {"err_msg": error_messages[0]},
            status=status.HTTP_400_BAD_REQUEST
        )

class LoginView(views.APIView):

    @swagger_auto_schema(request_body=LoginSerializer)
    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        if serializer.is_valid():
            user = serializer.user
            tokens = serializer.get_tokens()

            return Response({
                "message": "로그인 성공",
                "user_id": user.user_id,
                "login_id": user.login_id,
                "full_name": user.full_name,
                "verification_level": user.verification_level,
                "access_token": tokens["access"],
                "refresh_token": tokens["refresh"]
            }, status=status.HTTP_200_OK)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class MyPageView(views.APIView):
    permission_classes = [IsAuthenticated]
    """
    마이페이지 정보 조회
    """
    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "user_id": openapi.Schema(type=openapi.TYPE_INTEGER),
            },
            required=["user_id"],
            example={"user_id":1}
        )
    )
    def post(self, request, format=None):
        user_id = request.data.get('user_id')
        
        user = get_object_or_404(User, user_id=user_id)
        
        serializer = MyPageSerializer(user)
        data = serializer.data
        return Response(data, status=status.HTTP_200_OK)

class IdentityVerificationLevelView(views.APIView):
    permission_classes = [IsAuthenticated]
    """
    내 인증 상태 조회
    """
    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "user_id": openapi.Schema(type=openapi.TYPE_INTEGER),
            },
            required=["user_id"],
            example={"user_id":1}
        )
    )
    def post(self, request, format=None):
        user_id = request.data.get('user_id')
        
        user = get_object_or_404(User, user_id=user_id)
        
        return Response(
            {
                'message': '본인인증 단계 조회 성공',
                'full_name': user.full_name,
                'verification_level': user.verification_level,
            },
            status=status.HTTP_200_OK
        )

class IdentityVerificationRecordView(views.APIView):
    permission_classes = [IsAuthenticated]
    """
    인증 정보 저장
    """    
    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "user_id": openapi.Schema(type=openapi.TYPE_INTEGER),
                "next_verification_level": openapi.Schema(type=openapi.TYPE_STRING),
                "is_success": openapi.Schema(type=openapi.TYPE_BOOLEAN),
                "verification_result": openapi.Schema(type=openapi.TYPE_STRING) # CX 호출 결과 반환된 (암호화된) 토큰을 그대로 전달
            },
            required=["user_id", "next_verification_level", "is_success"],
            example={
                "user_id":1,
                "next_verification_level": "general",
                "is_success": True,
                "verification_result": "eyJhbGciOiJIUzI1NiJ9.eyJjaSI6IlBjSDBmd2I0bmNRUkdVeDZEV0NCWkU4UVRmeW4xckIwZWJUV1FoUERScTJpT0VndHFndWZNZlU5U1hyQjVDTXl0ZHdmNEF0UDU2dWdHM0JWUWhkRXByOG8iLCJwaWQiOiJjb2tha2FvIiwibmFtZSI6Iu2Zjeq4uOuPmSIsInBob25lIjoiMDEwMTIzNDEyMzQiLCJiaXJ0aGRheSI6IjIwMDEwNTIwIiwicHJvdmlkZXIiOiJjb2tha2FvIiwidGhyb3VnaENBIjoiZmFsc2UiLCJqdGkiOiI5NGYxNWUzYWZmYzA0ODE3YjE0ZDM0MzAzMmJhNjBiMDZ4aXVuY2h3IiwiaXNzIjoib2FjeC1zZXJ2ZXItWW91ck5hbWUiLCJzdWIiOiJBRlRFUl9SRVNVTFQiLCJpYXQiOjE3NDU0NzYyMTksImV4cCI6MTc0NTQ3NjIxOSwicHJpIjoieVpKS0hLRzI2bVBMWC8zTy9wMGRMczc5MkIyR2JoZE1OYTRPb3NCRHZnQT0ifQ.MvJHH8X3-I5hUmQ_fQZBOqcN7jxm_mbbkOMeLeRm8JY"
                                        # {   "did": None,
                                        #     "pid": "cokakao",
                                        #     "name": "홍길동",
                                        #     "phone": "010-0000-0000", 
                                        #     "birthday": "20021215",
                                        #     "sex": "M",
                                        #     "provider": "cokakao"
                                        # }
            }
        )
    )
    def post(self, request, format=None):
        user_id = request.data.get('user_id')
        next_level = request.data.get('next_verification_level')
        is_success = request.data.get('is_success')
        token = request.data.get('verification_result') # not success이면 null
        
        user = get_object_or_404(User, user_id=user_id)
        
        # 본인인증 결과 JWT 토큰 파싱
        if is_success:
            encoded_payment = token.split('.')[1]
            verification_result = json.loads(base64.urlsafe_b64decode(encoded_payment + '=' * (4 - len(encoded_payment) % 4)))
            # try:
            #     parse_success, verification_result, error_type = self.parse_token_via_api(token) # (CX API 호출)
                
            #     # 파싱 실패 시
            #     if not parse_success:
            #         # client 문제면 400_BAD_REQUEST 반환
            #         if error_type == 'client_error':
            #             return Response({
            #             'message': verification_result, # 파싱API 반환값 중 clientMessage
            #             'error_code': 'token_parsing_client'
            #         }, status=status.HTTP_400_BAD_REQUEST)
                    
            #         # server 문제면 503_SERVICE_UNAVAILABLE 반환
            #         else:
            #             return Response({
            #                 'message': '본인인증 결과 토큰 파싱 API 호출 실패',
            #                 'error_code': 'token_parsing_server'
            #             }, status=status.HTTP_503_SERVICE_UNAVAILABLE)
                    
            # except Exception as e:
            #     print(f"본인인증 처리 중 오류 발생: {str(e)}")
            #     return Response({
            #         'message': '본인인증 결과 토큰 파싱 API 호출 실패',
            #         'error_code': 'token_parsing_server'
            #     }, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        
        # 인증 시도 기록
        attemp_record = UserVerificationAttempt.objects.create(
            user_id = int(user_id),
            prev_verification_level = user.verification_level,
            next_verification_level = next_level,
            is_successful = is_success
        )
        attemp_record.save()
        
        # (성공 시에만) 수집한 개인정보 DB에 저장
        if is_success:
            # CI 가공해서 식별키 생성
            original_ci = verification_result.get('ci')
            processed_ci = self.process_ci_with_hmac_sha256(original_ci)
            if User.objects.filter(processed_ci = processed_ci).exclude(user_id = user_id).exists(): # CI 동일한 계정 있으면
                return Response({
                    'message': '다른 계정에서 인증된 사용자',
                    'error_code': 'duplicated_ci'
                }, status=status.HTTP_400_BAD_REQUEST)
            user.processed_ci = processed_ci
            # 인증 상태, 시각 업데이트
            if next_level == 'mobile_id': # 추가VC인증이면 level 바로 업뎃, 일반인증이면 DID 발급 성공 시 update_verification_level 함수 호출
                user.verification_level = next_level
            user.last_verification_datetime = timezone.now()
            # 필수 수집 정보
            user.full_name = verification_result.get('name')
            user.phone_number = verification_result.get('telno') or verification_result.get('phone')
            # 선택 수집 정보 (추가VC인증에선 여기까지 필수)
            birthday = verification_result.get('birth') or verification_result.get('birthday')
            user.birth_date = datetime.strptime(birthday, '%Y%m%d').date() if birthday else None
            user.sex = verification_result.get('sex') or verification_result.get('gender')
            # 추가VC인증 기록
            if next_level == 'mobile_id':
                user.address = verification_result.get('address')
            
            user.save()
            
        return Response(
            {
                'message': '본인인증 결과 저장 완료',
                'full_name': user.full_name,
                'verification_level': user.verification_level,
            },
            status=status.HTTP_201_CREATED
        )
    
    # CX 토큰 파싱 API 호출
    def parse_token_via_api(self, token:str) -> tuple[bool, dict, str]: # parsing_success, result, error_type ("server/client_error")
        try:
            api_url = "https://cx.raonsecure.co.kr:18543/oacx/api/v1.0/trans/token"
            headers = { 'Content-Type': 'application/json' }
            payload = { 'token': token }
            
            # API 호출
            response = requests.post(
                api_url, 
                json=payload, 
                headers=headers,
                timeout=30  # 30초 타임아웃
            )
            
            if response.status_code == 200:
                api_result = response.json()
                if api_result.get("oacxCode") == "OACX_SUCCESS":
                    return True, api_result['data'], None # 파싱 결과
                else: #OACX_TOKEN_ERROR
                    return False, api_result['clientMessage'], 'client_error' # 에러메시지
            
            print(f"토큰 파싱 API 응답 상태: {response.status_code}")
            print(f"토큰 파싱 API 응답 내용: {response.text}")
            return False, None, 'server_error'
        except requests.exceptions.Timeout:
            print("토큰 파싱 API 타임아웃 발생")
            return False, None, 'server_error'
        except requests.exceptions.ConnectionError:
            print("토큰 파싱 API 연결 오류")
            return False, None, 'server_error'
        except Exception as e:
            print(f"토큰 파싱 API 호출 중 예외 발생: {str(e)}")
            return False, None, 'server_error'
    
    # CI 가공 (HMAC-SHA256 방법, 환경변수 시크릿 키 사용)
    def process_ci_with_hmac_sha256(self, ci):
        secret_key = settings.CI_SECRET_KEY
        if not secret_key:
            print("ERROR: 환경변수에 CI_SECRET_KEY 없음")
            return None
        
        return hmac.new(
            secret_key.encode('utf-8'),
            ci.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()

def update_verification_level(user_id) -> str:
    user = get_object_or_404(User, user_id=user_id)
    
    IDENTITY_VERIFICATION_LEVEL = [
        'none', # 미인증
        'general', # 일반 인증
        'mobile_id' # 완전 인증 (mobile_id_totally)
    ]
    prev_level_idx = IDENTITY_VERIFICATION_LEVEL.index(user.verification_level)
    next_level_idx = prev_level_idx + 1 if prev_level_idx < 2 else 2
    next_level = IDENTITY_VERIFICATION_LEVEL[next_level_idx]
    
    user.verification_level = next_level
    user.save()
    
    return next_level


import uuid
class CreateDidView(views.APIView):
    def create_temp_did(self):
        # 임시 DID 생성 (UUID 기반)
        method_name = "weticket"
        unique_id = str(uuid.uuid4())
        return f"did:{method_name}:{unique_id}"

    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            required=["user_id", "public_key"],
            properties={
                "user_id": openapi.Schema(type=openapi.TYPE_INTEGER, description="사용자 ID"),
                "public_key": openapi.Schema(type=openapi.TYPE_STRING, description="공개키"),
                "attestation": openapi.Schema(type=openapi.TYPE_STRING, description="Key Attestation JWT 또는 null", nullable=True),
            },
            example={
                "user_id": 1,
                "public_key": "d3k3ks0d9fkj3",
                "attestation": None
            }
        ),
        responses={
            200: openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={
                    "did": openapi.Schema(type=openapi.TYPE_STRING, description="발급된 DID"),
                    "status": openapi.Schema(type=openapi.TYPE_STRING, description="성공 여부 메시지"),
                }
            ),
            400: "잘못된 요청"
        }
    )
    def post(self, request):
        user_id = request.data.get("user_id")
        public_key = request.data.get("public_key")
        attestation = request.data.get("attestation", None)

        if user_id is None or public_key is None:
            return Response({"error": "user_id와 public_key는 필수입니다."}, status=status.HTTP_400_BAD_REQUEST)

        # TODO: 실제 공개키 검증이나 attestation 검증 로직이 필요하다면 여기 추가

        did = self.create_temp_did()

        # TODO: 필요하면 user_id와 공개키, DID 매핑 DB 저장 로직 추가

        return Response({
            "did": did,
            "status": "success"
        }, status=status.HTTP_200_OK)
