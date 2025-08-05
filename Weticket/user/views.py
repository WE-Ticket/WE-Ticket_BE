from django.shortcuts import render
from rest_framework import status, views
from rest_framework.response import Response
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
from .services.key_manager import KeyManager
from .services.did_manager import DIDManager
from .services.utils import sha256_digest, create_proof, attach_signature
        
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
            print("본인인증 결과: ", verification_result)
            
        user = get_object_or_404(User, user_id=user_id)
        
        # did 구하기
        did = ''
        if is_success:
            if next_level in ['mobile_id', 'mobile_id_totally'] :
                did = verification_result['did']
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
            user.full_name = verification_result['name']
            user.phone_number = verification_result['phone']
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

did_manager = DIDManager()
key_manager = KeyManager()
class DIDAuthView(views.APIView):
    def post(self, request):
        did = request.data.get("did")
        key_id = request.data.get("key_id")
        nonce = request.data.get("nonce", "random_nonce_123")

        did_doc = did_manager.get_document(did)
        if not did_doc:
            return Response({"error": "DID not found"}, status=404)

        proof = create_proof(did, key_id, purpose="authentication")
        payload = {
            "did": did,
            "authNonce": nonce,
            "proof": proof
        }

        digest = sha256_digest(json.dumps(payload).encode())
        signature = key_manager.sign(key_id, digest)
        proof = attach_signature(proof, signature.encode() if isinstance(signature, str) else signature)

        payload["proof"] = proof
        return Response(payload)
class RegisterDIDView(views.APIView):
    def post(self, request):
        owner_did_doc = request.data.get("ownerDidDoc")
        if isinstance(owner_did_doc, str):
            try:
                owner_did_doc = json.loads(owner_did_doc)
            except Exception:
                return Response({"error": "Invalid ownerDidDoc format"}, status=400)

        did = owner_did_doc.get("id")
        key_id = owner_did_doc.get("publicKey", [{}])[0].get("id")
        public_key_pem = owner_did_doc.get("publicKey", [{}])[0].get("publicKeyPem")

        if not did or not key_id or not public_key_pem:
            return Response({"error": "Missing DID or public key info"}, status=400)

        # 이미 등록된 DID 중복 체크
        if User.objects.filter(did=did).exists():
            return Response({"error": "DID already registered"}, status=409)

        # proof 필드 검사
        proof = owner_did_doc.get("proof")
        if not proof:
            return Response({"error": "Missing proof"}, status=400)

        try:
            proof_value = proof["proofValue"]
            verification_method = proof["verificationMethod"]
            # 서명 검증 생략
        except KeyError:
            return Response({"error": "Invalid proof format"}, status=400)

        # username 파라미터가 필수라고 가정
        login_id = request.data.get("login_id")
        if not login_id:
            return Response({"error": "Missing login_id"}, status=400)

        # 해당 login_id 유저 조회
        try:
            user = User.objects.get(login_id=login_id)
        except User.DoesNotExist:
            return Response({"error": "User not found"}, status=404)

        # User 모델에 did, public_key, 등록 시간 업데이트
        user.did = did
        # public_key 필드는 User 모델에 없으니, 필요한 경우 확장하세요
        # user.public_key = public_key_pem
        user.registered_at = timezone.now()
        user.save()

        # InvokedDidDoc 생성 (더미 서명 포함)
        invoked_doc = {
            "id": did,
            "publicKey": [{
                "id": key_id,
                "type": "EcdsaSecp256r1VerificationKey2019",
                "controller": did,
                "publicKeyPem": public_key_pem,
            }],
            "authentication": [key_id],
            "created": datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
            "proof": {
                "type": "DummySignature",
                "created": datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
                "proofPurpose": "assertionMethod",
                "verificationMethod": verification_method,
                "proofValue": "dummy-signature"
            }
        }

        # 블록체인 등록 연동은 TODO

        return Response({"message": "DID registered successfully", "invokedDidDoc": invoked_doc}, status=201)