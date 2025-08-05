from django.shortcuts import render
from rest_framework import status, views
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from .serializers import *
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
from .models import *
from transfer.models import TransferTracking
from django.shortcuts import get_object_or_404
from datetime import datetime
import uuid
import base64
import json
import requests
        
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
    def create_temp_did(self):
        """
        임시 DID 생성 함수 (UUID 기반)
        """
        method_name="temp"
        unique_id = str(uuid.uuid4())
        return f"did:{method_name}:{unique_id}"
    
    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "user_id": openapi.Schema(type=openapi.TYPE_INTEGER),
                "next_verification_level": openapi.Schema(type=openapi.TYPE_STRING),
                "is_success": openapi.Schema(type=openapi.TYPE_BOOLEAN),
                "verification_result": openapi.Schema(type=openapi.TYPE_STRING) # CX 호출 결과 반환된 (암호화된) 토큰을 그대로 전달
                    # properties={
                    #     "did": openapi.Schema(type=openapi.TYPE_STRING),
                    #     "pid": openapi.Schema(type=openapi.TYPE_STRING),
                    #     "name": openapi.Schema(type=openapi.TYPE_STRING),
                    #     "phone": openapi.Schema(type=openapi.TYPE_STRING),
                    #     "birthday": openapi.Schema(type=openapi.TYPE_STRING),
                    #     "sex": openapi.Schema(type=openapi.TYPE_STRING),
                    #     "provider": openapi.Schema(type=openapi.TYPE_STRING),
                    # }                            
                # )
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
        # method = request.data.get('verification_method') # verification_result['pid']
        next_level = request.data.get('next_verification_level')
        is_success = request.data.get('is_success')
        token = request.data.get('verification_result') # not success이면 null
        
        # 본인인증 결과 JWT 토큰 파싱
        if is_success:
            encoded_payment = token.split('.')[1]
            verification_result = json.loads(base64.urlsafe_b64decode(encoded_payment + '=' * (4 - len(encoded_payment) % 4)))
            print("본인인증 결과: ", verification_result) # 테스트용이라 추후 삭제
            
        user = get_object_or_404(User, user_id=user_id)
        
        # did 구하기
        did = ''
        if is_success:
            if next_level in ['mobile_id', 'mobile_id_totally'] :
                did = verification_result['userDid']
            elif next_level == 'general' and user.did == None: # 이미 발급된 임시 did 있으면 재발급X
                did = self.create_temp_did()

        # 인증 시도 기록
        attemp_record = UserVerificationAttempt.objects.create(
            user_id = int(user_id),
            # verification_method = method,
            prev_verification_level = user.verification_level,
            next_verification_level = next_level,
            is_successful = is_success
        )
        attemp_record.save()
        
        # (성공 시에만) 수집한 개인정보 DB에 저장 (XXX: 암호화 필요)
        if is_success:
            # 인증 상태, 시각 업데이트
            user.verification_level = next_level
            user.last_verification_datetime = timezone.now()
            # 필수 수집 정보
            if did != '':
                user.did = did
            # user.full_name = verification_result['name'] # 파싱 에러날까봐 일단 주석
            # user.phone_number = verification_result['phone'] # 파싱 에러날까봐 일단 주석 (모바일신분증에선 telno)
            # 선택 수집 정보 (추가VC인증에선 여기까지 필수)
            user.birth_date = datetime.strptime(verification_result['birthday'], '%Y%m%d').date() if 'birthday' in verification_result.keys() else None
            user.sex = verification_result['sex']  if 'sex' in verification_result.keys() else None
            user.save()
            
            # 추가VC인증 기록
            if next_level == 'mobile_id_totally':
                if TransferTracking.objects.filter(user__user_id=user_id).exists():
                    transfer_tracking = get_object_or_404(TransferTracking, user__user_id=user_id)
                    transfer_tracking.address = verification_result['address']
                    transfer_tracking.updated_at = timezone.now()
                    transfer_tracking.save()
                else:
                    transfer_tracking = TransferTracking.objects.create(
                        user = user,
                        address = verification_result['address']
                    )
                    transfer_tracking.save()
        
        return Response(
            {
                'message': '본인인증 결과 저장 완료',
                'full_name': user.full_name,
                'verification_level': user.verification_level,
            },
            status=status.HTTP_201_CREATED
        )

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
