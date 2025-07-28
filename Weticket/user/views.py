from django.shortcuts import render
from rest_framework import status, views
from rest_framework.response import Response
from .serializers import *
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
from .models import *
from django.shortcuts import get_object_or_404
from datetime import datetime
import uuid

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
                "verification_method": openapi.Schema(type=openapi.TYPE_STRING),
                "is_success": openapi.Schema(type=openapi.TYPE_BOOLEAN),
                "verification_result": openapi.Schema(type=openapi.TYPE_OBJECT, #TODO: serializer 이용해서 가독성 좋게 수정할 것
                    properties={
                        "did": openapi.Schema(type=openapi.TYPE_STRING),
                        "pid": openapi.Schema(type=openapi.TYPE_STRING),
                        "name": openapi.Schema(type=openapi.TYPE_STRING),
                        "phone": openapi.Schema(type=openapi.TYPE_STRING),
                        "birthday": openapi.Schema(type=openapi.TYPE_STRING),
                        "sex": openapi.Schema(type=openapi.TYPE_STRING),
                        "provider": openapi.Schema(type=openapi.TYPE_STRING),
                    }                            
                )
            },
            required=["user_id", "verification_method", "is_success"],
            example={
                "user_id":1,
                "verification_method": "cokakao",
                "is_success": True,
                "verification_result": {    "did": None,
                                            "pid": "cokakao",
                                            "name": "홍길동",
                                            "phone": "010-0000-0000", 
                                            "birthday": "20021215",
                                            "sex": "M",
                                            "provider": "cokakao"
                                        }
            }
        )
    )
    def post(self, request, format=None):
        user_id = request.data.get('user_id')
        method = request.data.get('verification_method') # verification_result['pid']
        is_success = request.data.get('is_success')
        verification_result = request.data.get('verification_result') # not success이면 null

        user = get_object_or_404(User, user_id=user_id)
        
        # level, did 구하기
        mobile_id_list = ["coidentitydocument", "comdl", "comnh", "comrc", "coresidence"]
        level = ''
        did = ''
        if is_success:
            if method in mobile_id_list:
                level = 'mobile_id'
                did = verification_result['did']
            else:
                level = 'general'
                did = self.create_temp_did() if user.did == None else '' # 이미 발급된 임시 did 있으면 재발급X

        # 인증 시도 기록
        attemp_record = UserVerificationAttempt.objects.create(
            user_id = int(user_id),
            verification_method = method,
            prev_verification_level = user.verification_level,
            new_verification_level = level if is_success else user.verification_level,
            is_successful = is_success
        )
        attemp_record.save()
        
        # (성공 시에만) 수집한 개인정보 DB에 저장 (XXX: 암호화 필요)
        if is_success:
            # 인증 상태, 시각 업데이트
            user.verification_level = level
            user.last_verification_datetime = timezone.now()
            # 필수 수집 정보
            if did != '':
                user.did = did
            user.full_name = verification_result['name']
            user.phone_number = verification_result['phone']
            # 선택 수집 정보
            user.birth_date = datetime.strptime(verification_result['birthday'], '%Y%m%d').date()  if verification_result['birthday'] else None
            user.sex = verification_result['sex']  if verification_result['sex'] else None
            user.save()
        
        return Response(
            {
                'message': '본인인증 결과 저장 완료',
                'user_id': user.user_id,
                'is_success': is_success,
                'verification_method': method,
                'verification_level': level if is_success else user.verification_level,
            },
            status=status.HTTP_201_CREATED
        )