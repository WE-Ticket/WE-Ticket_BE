from django.shortcuts import render
from rest_framework import status, views
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.permissions import AllowAny
from rest_framework_simplejwt.views import TokenRefreshView
from .serializers import *
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
from .models import *
from django.shortcuts import get_object_or_404
from datetime import datetime
import random
from datetime import timedelta
from django.utils import timezone
from .blockchain_did import get_did_doc_from_besu, register_did_to_besu
import uuid
import base64
import json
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

class CheckPhoneDuplicateView(views.APIView):

    @swagger_auto_schema(
        manual_parameters=[
            openapi.Parameter(
                'phone_number',
                openapi.IN_QUERY,
                description="중복 확인할 전화번호",
                type=openapi.TYPE_STRING,
                required=True
            )
        ],
        responses={
            200: openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={
                    'is_duplicate': openapi.Schema(type=openapi.TYPE_BOOLEAN, description='중복 여부'),
                }
            ),
            400: 'phone_number 파라미터 누락 에러'
        }
    )
    def get(self, request, format=None):
        phone_number = request.query_params.get('phone_number', None)
        if phone_number is None:
            return Response({"error": "phone_number 파라미터가 필요합니다."}, status=status.HTTP_400_BAD_REQUEST)

        is_duplicate = User.objects.filter(phone_number=phone_number).exists()
        return Response({"is_duplicate": is_duplicate}, status=status.HTTP_200_OK)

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
    authentication_classes = []
    permission_classes = [AllowAny]
    @swagger_auto_schema(request_body=LoginSerializer)
    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        if serializer.is_valid():
            user = serializer.user
            tokens = serializer.get_tokens()
            
            # 앱 삭제 후 재설치 시 처리
            data = serializer.validated_data
            app_id = data["app_id"]
            is_new_install = data["is_new_install"]
            if user.app_id == None: # 회원가입 후 첫 로그인 시
                user.app_id = app_id # app_id 저장
                user.save()
            elif is_new_install or user.app_id != app_id: # 앱 재설치 시
                user.verification_level = 'none' # 인증레벨/DID 초기화
                user.did = None
                user.app_id = app_id # app_id 업데이트
                user.save()
            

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

class DeleteAccountView(views.APIView):
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "password": openapi.Schema(type=openapi.TYPE_STRING, description="현재 비밀번호")
            },
            required=["password"],
            example={
                "password": "현재비밀번호"
            }
        ),
        responses={
            200: openapi.Response(description="회원 탈퇴 완료"),
            400: openapi.Response(description="잘못된 요청"),
            403: openapi.Response(description="비밀번호 불일치 또는 이미 탈퇴한 계정"),
        }
    )
    def delete(self, request):
        user = request.user
        password = request.data.get("password")

        if not password:
            return Response(
                {"error": "비밀번호를 입력해주세요."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if not user.check_password(password):
            return Response(
                {"error": "비밀번호가 올바르지 않습니다."},
                status=status.HTTP_403_FORBIDDEN
            )

        if user.is_deleted:
            return Response(
                {"error": "이미 탈퇴된 계정입니다."},
                status=status.HTTP_400_BAD_REQUEST
            )

        user.is_deleted = True
        user.deleted_at = timezone.now()
        user.save()

        return Response({"message": "회원 탈퇴 완료"}, status=status.HTTP_200_OK)
class LogoutView(views.APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        user = request.user

        user.current_session_id = None
        user.save(update_fields=["current_session_id"])

        return Response({"message": "로그아웃 완료"}, status=status.HTTP_200_OK)

def send_sms_mock(phone_number, code): 
    print(f"[MOCK SMS] {phone_number} -> 인증코드: {code}") 
    return phone_number, code

class FindIDView(views.APIView):
    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "phone_number": openapi.Schema(type=openapi.TYPE_STRING, description="휴대폰 번호"),
            },
            required=["phone_number"],
            example={"phone_number": "01012345678"}
        ),
        responses={
            200: openapi.Response(
                description="인증코드 발송 성공",
                examples={
                    "application/json": {
                        "message": "인증코드가 발송되었습니다.",
                        "phone_number": "01012345678",
                        "verification_code": "123456"
                    }
                }
            ),
            404: openapi.Response(description="해당 전화번호의 회원이 없습니다."),
        }
    )
    def post(self, request):
        phone_number = request.data.get("phone_number")
        try:
            user = User.objects.get(phone_number=phone_number)
        except User.DoesNotExist:
            return Response({"error": "해당 전화번호의 회원이 없습니다."}, status=404)

        code = str(random.randint(100000, 999999))
        phone_number, sent_code = send_sms_mock(phone_number, code)
        PhoneVerification.objects.update_or_create(
            phone_number=phone_number,
            defaults={"code": code, "expires_at": timezone.now() + timedelta(minutes=5)}
        )

        return Response({
            "message": "인증코드가 발송되었습니다.",
            "phone_number": phone_number,
            "verification_code": sent_code
        })

class VerifyIDView(views.APIView):
    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "phone_number": openapi.Schema(type=openapi.TYPE_STRING, description="휴대폰 번호"),
                "code": openapi.Schema(type=openapi.TYPE_STRING, description="인증 코드"),
            },
            required=["phone_number", "code"],
            example={"phone_number": "01012345678", "code": "123456"}
        ),
        responses={
            200: openapi.Response(
                description="인증 성공",
                examples={
                    "application/json": {
                        "message": "인증 성공",
                        "login_id": "user123"
                    }
                }
            ),
            404: openapi.Response(description="사용자를 찾을 수 없습니다."),
            400: openapi.Response(description="인증코드가 올바르지 않거나 만료되었습니다."),
        }
    )
    def post(self, request):
        phone_number = request.data.get("phone_number")
        code = request.data.get("code")

        try:
            user = User.objects.get(phone_number=phone_number)
        except User.DoesNotExist:
            return Response({"error": "사용자를 찾을 수 없습니다."}, status=404)
        
        try:
            verification = PhoneVerification.objects.get(phone_number=phone_number)
        except PhoneVerification.DoesNotExist:
            return Response({"error": "인증코드가 존재하지 않습니다."}, status=404)

        if not verification.is_valid(code):
            return Response({"error": "인증코드가 올바르지 않거나 만료되었습니다."}, status=400)

        verification.delete()

        return Response({
            "message": "인증 성공",
            "login_id": user.login_id
        })


class FindPasswordView(views.APIView):
    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "phone_number": openapi.Schema(type=openapi.TYPE_STRING, description="휴대폰 번호"),
                "login_id": openapi.Schema(type=openapi.TYPE_STRING, description="로그인 아이디"),
            },
            required=["phone_number", "login_id"],
            example={"phone_number": "01012345678", "login_id": "user123"}
        ),
        responses={
            200: openapi.Response(
                description="인증코드 발송 성공",
                examples={
                    "application/json": {
                        "message": "인증코드가 발송되었습니다.",
                        "login_id": "user123",
                        "phone_number": "01012345678",
                        "verification_code": "123456"
                    }
                }
            ),
            404: openapi.Response(description="사용자를 찾을 수 없습니다."),
        }
    )
    def post(self, request):
        phone_number = request.data.get("phone_number")
        login_id = request.data.get("login_id")

        try:
            user = User.objects.get(phone_number=phone_number, login_id=login_id)
        except User.DoesNotExist:
            return Response({"error": "사용자를 찾을 수 없습니다."}, status=404)

        code = str(random.randint(100000, 999999))
        phone_number, code = send_sms_mock(phone_number, code)
        PhoneVerification.objects.update_or_create(
            phone_number=phone_number,
            defaults={"code": code, "expires_at": timezone.now() + timedelta(minutes=5)}
        )
        return Response({
            "message": "인증코드가 발송되었습니다.",
            "login_id": login_id,
            "phone_number": phone_number,
            "verification_code": code
        })

class VerifyPasswordView(views.APIView):
    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "phone_number": openapi.Schema(type=openapi.TYPE_STRING, description="휴대폰 번호"),
                "login_id": openapi.Schema(type=openapi.TYPE_STRING, description="로그인 아이디"),
                "code": openapi.Schema(type=openapi.TYPE_STRING, description="인증 코드"),
            },
            required=["phone_number", "login_id", "code"],
            example={"phone_number": "01012345678", "login_id": "user123", "code": "123456"}
        ),
        responses={
            200: openapi.Response(
                description="인증 성공",
                examples={
                    "application/json": {
                        "message": "인증 성공",
                        "login_id": "user123",
                        "can_reset_password": True
                    }
                }
            ),
            404: openapi.Response(description="사용자를 찾을 수 없습니다."),
            400: openapi.Response(description="인증코드가 올바르지 않거나 만료되었습니다."),
        }
    )
    def post(self, request):
        phone_number = request.data.get("phone_number")
        login_id = request.data.get("login_id")
        code = request.data.get("code")

        try:
            user = User.objects.get(phone_number=phone_number, login_id=login_id)
        except User.DoesNotExist:
            return Response({"error": "사용자를 찾을 수 없습니다."}, status=404)

        try:
            verification = PhoneVerification.objects.get(phone_number=phone_number)
        except PhoneVerification.DoesNotExist:
            return Response({"error": "인증코드가 존재하지 않습니다."}, status=404)

        if not verification.is_valid(code):
            return Response({"error": "인증코드가 올바르지 않거나 만료되었습니다."}, status=400)

        verification.login_id_verified = True
        verification.save()

        return Response({
            "message": "인증 성공",
            "login_id": user.login_id,
            "can_reset_password": True
        })

class ResetPasswordView(views.APIView):
    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "phone_number": openapi.Schema(type=openapi.TYPE_STRING, description="휴대폰 번호"),
                "login_id": openapi.Schema(type=openapi.TYPE_STRING, description="로그인 아이디"),
                "new_password": openapi.Schema(type=openapi.TYPE_STRING, description="새 비밀번호"),
            },
            required=["phone_number", "login_id", "new_password"],
            example={"phone_number": "01012345678", "login_id": "user123", "new_password": "newpassword123"}
        ),
        responses={
            200: openapi.Response(description="비밀번호 변경 성공"),
            404: openapi.Response(description="사용자를 찾을 수 없습니다."),
            400: openapi.Response(description="인증이 완료되지 않았거나 인증코드가 올바르지 않습니다."),
        }
    )
    def post(self, request):
        phone_number = request.data.get("phone_number")
        login_id = request.data.get("login_id")
        new_password = request.data.get("new_password")

        try:
            user = User.objects.get(phone_number=phone_number, login_id=login_id)
        except User.DoesNotExist:
            return Response({"error": "사용자를 찾을 수 없습니다."}, status=404)

        try:
            verification = PhoneVerification.objects.get(phone_number=phone_number)
        except PhoneVerification.DoesNotExist:
            return Response({"error": "인증코드가 존재하지 않습니다."}, status=400)

        if not verification.login_id_verified:
            return Response({"error": "인증이 완료되지 않았습니다."}, status=400)

        user.set_password(new_password)
        user.save()
        verification.delete()
        return Response({"message": "비밀번호가 성공적으로 변경되었습니다."})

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
            # encoded_payment = token.split('.')[1] # CX 없이 직접 파싱
            # verification_result = json.loads(base64.urlsafe_b64decode(encoded_payment + '=' * (4 - len(encoded_payment) % 4)))
            try:
                parse_success, verification_result, error_type = self.parse_token_via_api(token) # (CX API 호출)
                
                # 파싱 실패 시
                if not parse_success:
                    # client 문제면 400_BAD_REQUEST 반환
                    if error_type == 'client_error':
                        return Response({
                        'message': verification_result, # 파싱API 반환값 중 clientMessage
                        'error_code': 'token_parsing_client'
                    }, status=status.HTTP_400_BAD_REQUEST)
                    
                    # server 문제면 503_SERVICE_UNAVAILABLE 반환
                    else:
                        return Response({
                            'message': '본인인증 결과 토큰 파싱 API 호출 실패',
                            'error_code': 'token_parsing_server'
                        }, status=status.HTTP_503_SERVICE_UNAVAILABLE)
                    
            except Exception as e:
                print(f"본인인증 처리 중 오류 발생: {str(e)}")
                return Response({
                    'message': '본인인증 결과 토큰 파싱 API 호출 실패',
                    'error_code': 'token_parsing_server'
                }, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        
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
            existing_user = User.objects.filter(processed_ci = processed_ci).exclude(user_id = user_id).first()
            if existing_user: # CI 동일한 계정 있으면
                return Response({
                    'message': '다른 계정에서 인증된 사용자',
                    'error_code': 'duplicated_ci',
                    'existing_login_id': existing_user.login_id
                }, status=status.HTTP_409_CONFLICT)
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

from .blockchain_did import register_did_to_besu
from .did_utils import did_doc_tuple_to_dict, get_pubkey_from_did_doc, verify_did_auth_proof, verify_did_proof

class RegisterDIDView(views.APIView):
    permission_classes = [IsAuthenticated]
    @swagger_auto_schema(
        operation_description="DID Document 등록 API",
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            required=["user_id", "key_attestation", "owner_did_doc"],
            properties={
                "user_id": openapi.Schema(
                    type=openapi.TYPE_INTEGER,
                    description="사용자의 고유 ID (PK)"
                ),
                "key_attestation": openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    description="하드웨어 Key Attestation 데이터",
                    properties={
                        "keyId": openapi.Schema(type=openapi.TYPE_STRING),
                        "algorithm": openapi.Schema(type=openapi.TYPE_STRING),
                        "storage": openapi.Schema(type=openapi.TYPE_STRING),
                        "createdAt": openapi.Schema(type=openapi.TYPE_STRING, format="date-time"),
                    }
                ),
                "owner_did_doc": openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    description="등록할 DID Document JSON"
                ),
            },
        ),
        responses={
            201: "DID 등록 성공",
            400: "잘못된 요청 / 검증 실패",
            404: "사용자 미존재",
            409: "중복된 DID",
            500: "블록체인 등록 실패",
        }
    )
    def post(self, request):
        user_id = request.data.get("user_id")
        key_attestation = request.data.get("key_attestation")
        owner_did_doc = request.data.get("owner_did_doc")

        # 1. 입력 값 기본 검증
        if not all([user_id, key_attestation, owner_did_doc]):
            return Response({"error": "Missing required fields: user_id, key_attestation, owner_did_doc are required."}, status=400)

        if isinstance(owner_did_doc, str):
            try:
                owner_did_doc = json.loads(owner_did_doc)
            except Exception:
                return Response({"error": "Invalid owner_did_doc format. Must be a valid JSON."}, status=400)

        did = owner_did_doc.get("id")
        if not did:
            return Response({"error": "Missing 'id' field in DID document."}, status=400)

        # 2. 공개키 비교
        print("[DEBUG] 1/4: 보증된 공개키와 DID 문서 공개키 비교 시작...")
        try:
            vm = owner_did_doc.get("verificationMethod", [{}])[0]
            doc_public_key_multibase = vm.get("publicKeyMultibase")
            if not doc_public_key_multibase:
                raise ValueError("publicKeyMultibase not found in DID Document")
        except (IndexError, AttributeError, ValueError) as e:
             return Response({"error": f"Invalid verificationMethod format: {e}"}, status=400)
        print("[DEBUG] 1/4: DID 문서에서 공개키 추출 완료.")


        # 3. DID 문서 서명 검증 (실제 운영 시 주석 해제)
        print("[DEBUG] 2/4: DID 문서 서명 검증 시작...")
        if not verify_did_proof(owner_did_doc):
             return Response({"error": "Invalid DID document signature."}, status=400)
        print("[DEBUG] 2/4: DID 문서 서명 검증 성공")

        # 5. 사용자 및 DID 중복 등록 체크
        print("[DEBUG] 3/4: 사용자 및 DID 중복 체크 시작...")
        
        # 5-1.DID 문자열 자체에 대한 중복 체크
        # 요청된 DID가 DB에 이미 존재하는지 확인
        if User.objects.filter(did=did).exists():
            return Response({"error": f"This DID '{did}' is already registered."}, status=409)

        # 5-2. 사용자 계정 유효성 및 중복 체크
        try:
            user = User.objects.get(pk=user_id)
        except User.DoesNotExist:
            return Response({"error": f"User with id '{user_id}' not found."}, status=404)
        
        # 이 사용자가 이미 다른 DID를 발급받았는지 확인
        #if user.did:
        #    return Response({"error": "This user account already has a registered DID."}, status=409)

        # CI 값 존재 여부 등 기타 조건 확인
        if not user.processed_ci:
            return Response({"error": "User CI hash is missing. Prerequisite not met."}, status=400)
            
        print("[DEBUG] 3/4: 사용자 및 DID 중복 체크 완료.")

        # 6. 블록체인 등록 및 DB 저장
        print("[DEBUG] 4/4: 블록체인 등록 절차 시작...")
        
        # 블록체인에 등록할 Invoked DID Document 생성 (서버가 보증)
        now_iso = timezone.now().strftime("%Y-%m-%dT%H:%M:%SZ")
        version_id = owner_did_doc.get("versionId", "1")
        key_id = vm.get("id")
        controller = owner_did_doc.get("controller", "")
        
        #invoked_doc 딕셔너리
        invoked_doc = {
            "@context": owner_did_doc.get("@context", ["https://www.w3.org/ns/did/v1"]),
            "assertionMethod": owner_did_doc.get("assertionMethod", []),
            "authentication": owner_did_doc.get("authentication", []),
            "controller": controller,
            "created": now_iso,
            "deactivated": False,
            "id": did,
            "proof": { "type": "BlockchainTransaction" }, # 서버 등록용 proof
            "updated": now_iso,
            "verificationMethod": [{
                "id": key_id,
                "type": vm.get("type"),
                "controller": controller,
                "publicKeyMultibase": doc_public_key_multibase,
                "authType": vm.get("authType")
            }],
            "versionId": version_id,
        }

        success, nonce = register_did_to_besu(invoked_doc)
        if not success:
            return Response({"error": "Failed to register DID to the blockchain network."}, status=500)
        print("[DEBUG] 4/4: 블록체인 등록 성공.")

        # DB 최종 저장
        user.did = did
        user.public_key = doc_public_key_multibase
        user.verification_level = 'general'
        user.save()

        return Response({
            "message": "DID registered successfully",
            "invoked_did_doc": invoked_doc,
            "did": did,
            "initial_nonce": nonce
        }, status=201)
    

class DIDAuthEntryView(views.APIView):
    # DID Auth 통한 입장 승인/거부 API
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
    )
    
    def post(self, request):
        user_id = request.data.get("user_id")
        ticket_id = request.data.get("ticket_id")
        key_attestation = request.data.get("key_attestation")
        did_auth = request.data.get("did_auth")

        # 입력 값 기본 검증
        if not all([user_id, ticket_id, key_attestation, did_auth]):
            return Response({"error": "Missing required fields: user_id, ticket_id, key_attestation, did_auth are required."}, status=400)

        if isinstance(did_auth, str):
            try:
                did_auth = json.loads(did_auth)
            except Exception:
                return Response({"error": "Invalid did_auth format. Must be a valid JSON."}, status=400)

        did = did_auth.get("did")
        if not did:
            return Response({"error": "Missing 'did' field in DID Auth document."}, status=400)
        
        # DID 공개키 조회, 공개키 반환
        try:
            success, did_doc_raw = get_did_doc_from_besu(did)
            print(f"[DEBUG] DID Doc from Besu : {did_doc_raw}")
        except Exception as e:
            print("[FAIL] get_did_doc_from_besu failed")
            return Response({"error": "Failed to resolve DID document."}, status=500)
        
        if not success or not did_doc_raw:
            return Response({"error": "DID document not found or resolution failed."},status=404)

        try:
            did_doc = did_doc_tuple_to_dict(did_doc_raw)
            public_key = get_pubkey_from_did_doc(did_doc)
        except Exception as e:
            print("[FAIL] get_pubkey_from_did_doc failed")
            return Response({"error": "Failed to extract public key from DID document."},status=422)
        if not public_key:
            return Response({"error": "Public key not present in DID document."}, status=422)
        
        # 공개키로 서명 검증
        try:
            verified = verify_did_auth_proof(did_auth, public_key)
        except Exception:
            print("[FAIL] verify_did_auth_proof raised")
            return Response({"error": "Verification process failed."}, status=500)
        if not verified:
            return Response({"error": "DID authentication failed: invalid signature/proof."}, status=401)
        
        # DID <-> 티켓 소유권 확인
        try:
            user = User.objects.get(pk=user_id, did=did)
        except User.DoesNotExist:
            return Response({"error": f"User with id '{user_id}' and DID '{did}' not found."}, status=404)
        
        # 아래 try-except 필요 없으면 post 함수 내에서 ticket_id = request.data.get("ticket_id") 줄 삭제
        try:
            ticket_ownership = TicketOwnership.objects.get(ticket__ticket_id=ticket_id,user=user)
            ticket_ownership.ticket_status = "completed"
            ticket_ownership.save()
        except TicketOwnership.DoesNotExist:
            return Response({"error": f"Ticket with id '{ticket_id}' is not owned by user with id '{user_id}'."}, status=404)

        # 티켓 입장 승인/거부 로직
        return Response({
            "message": "entry approved",
        })

class InquiryView(views.APIView):
    permission_classes = [IsAuthenticated]
    """
    1:1 문의하기 API
    """
    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "user_id": openapi.Schema(type=openapi.TYPE_INTEGER),
                "inquiry_title": openapi.Schema(type=openapi.TYPE_STRING),
                "inquiry_contents": openapi.Schema(type=openapi.TYPE_STRING),
            },
            required=["user_id", "inquiry_contents"],
            example={"user_id":1, "inquiry_title":None, "inquiry_contents": "문의내용입니다."}
        )
    )
    def post(self, request, format=None):
        user_id = request.data.get('user_id')
        inquiry_title = request.data.get('inquiry_title')
        inquiry_contents = request.data.get('inquiry_contents')

        user = get_object_or_404(User, user_id=user_id)
                
        inquiry = Inquiry.objects.create(
            user = user,
            inquiry_title = inquiry_title,
            inquiry_contents = inquiry_contents
        )
        return Response({"message": "문의 저장 성공"}, status=status.HTTP_201_CREATED)

class UserAgreementView(views.APIView):
    permission_classes = [IsAuthenticated]
    @swagger_auto_schema(
        request_body=UserAgreementSerializer,
        responses={
            200: openapi.Response(description="VC 추가 동의 성공"),
            400: openapi.Response(description="잘못된 요청")
        }
    )
    def post(self, request):
        serializer = UserAgreementSerializer(
            data=request.data,
            context={"user": request.user}
        )
        if serializer.is_valid():
            serializer.save()
            return Response({"success": True}, status=status.HTTP_200_OK)
        return Response({"success": False}, status=status.HTTP_400_BAD_REQUEST)
