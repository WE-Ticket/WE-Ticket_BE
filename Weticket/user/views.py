from django.shortcuts import render
from rest_framework import status, views
from rest_framework.response import Response
from .serializers import *
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
from .models import *
from django.shortcuts import get_object_or_404


term_type_keys = UserAgreement.get_term_type_keys()
# Create your views here.
class SignUpView(views.APIView):

    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "full_name": openapi.Schema(type=openapi.TYPE_STRING),
                "login_id": openapi.Schema(type=openapi.TYPE_STRING),
                "phone_number": openapi.Schema(type=openapi.TYPE_STRING),
                "login_password": openapi.Schema(type=openapi.TYPE_STRING),
                "agreements": openapi.Schema(
                    type=openapi.TYPE_ARRAY,
                    items=openapi.Schema(
                        type=openapi.TYPE_OBJECT,
                        properties={
                            "termType": openapi.Schema(
                                type=openapi.TYPE_STRING,
                                enum=term_type_keys
                            ),
                            "agreed": openapi.Schema(type=openapi.TYPE_BOOLEAN),
                            "agreedAt": openapi.Schema(type=openapi.TYPE_STRING, format="date"),
                        },
                        required=["termType", "agreed", "agreedAt"]
                    )
                )
            },
            required=["full_name", "login_id", "phone_number", "login_password", "agreements"],
            example={
                "full_name": "홍길동",
                "login_id": "gildong123",
                "phone_number": "01012345678",
                "login_password": "1234",
                "agreements": [
                    {
                        "termType": "SERVICE_TERMS",
                        "agreed": True,
                        "agreedAt": "2025-07-10"
                    },
                    {
                        "termType": "PRIVACY_POLICY",
                        "agreed": True,
                        "agreedAt": "2025-07-10"
                    }
                ]
            }
        )
    )
    def post(self, request):
        serializer = SignUpSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({"message": "회원가입 완료"}, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class LoginView(views.APIView):

    @swagger_auto_schema(request_body=LoginSerializer)
    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        if serializer.is_valid():
            user = User.objects.get(login_id=serializer.validated_data['login_id'])
            return Response({
                "message": "로그인 성공",
                "user_id": user.user_id,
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

class IdentityVerificationMethodView(views.APIView):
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
                'user_id': user.user_id,
                'identity_verification_method': user.identity_verification_method,
                'last_verification_datetime': user.last_verification_datetime
                
            },
            status=status.HTTP_200_OK
        )

class IdentityVerificationRecordView(views.APIView):
    """
    인증 정보 저장
    """
    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "user_id": openapi.Schema(type=openapi.TYPE_INTEGER),
                "verification_result": openapi.Schema(type=openapi.TYPE_OBJECT, #TODO: serializer 이용해서 가독성 좋게 수정할 것
                    properties={
                        "ci": openapi.Schema(type=openapi.TYPE_STRING),
                        "pid": openapi.Schema(type=openapi.TYPE_STRING),
                        "name": openapi.Schema(type=openapi.TYPE_STRING),
                        "phone": openapi.Schema(type=openapi.TYPE_STRING),
                        "birthday": openapi.Schema(type=openapi.TYPE_STRING),
                        "provider": openapi.Schema(type=openapi.TYPE_STRING),
                    }                            
                )
            },
            required=["user_id", "verification_result"],
            example={
                "user_id":1,
                "verification_result": {    "ci": "Suikef/4fkl32jk0skFGnlasWk…",
                                            "pid": "cokakao",
                                            "name": "홍길동",
                                            "phone": "010-0000-0000", 
                                            "birthday": "20021215",
                                            "provider": "cokakao"
                                        },
            }
        )
    )
    def post(self, request, format=None):
        user_id = request.data.get('user_id')
        
        user = get_object_or_404(User, user_id=user_id)
        
        # TODO: DB에 저장 (암호화)
        
        return Response(
            {
                'message': '본인인증 결과 저장 성공',
                'user_id': user.user_id,
            },
            status=status.HTTP_201_CREATED
        )