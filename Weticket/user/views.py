from django.shortcuts import render
from rest_framework import status, views
from rest_framework.response import Response
from .serializers import *
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
from .models import *
from django.shortcuts import get_object_or_404
from datetime import datetime
from .blockchain_did import register_did_to_besu
import uuid
import base64
import json
        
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
from django.utils import timezone
from rest_framework import views
from rest_framework.response import Response
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from .models import User
from .blockchain_did import register_did_to_besu
from .did_utils import verify_did_proof
from .key_verifier import verify_key_attestation

class RegisterDIDView(views.APIView):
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
        # [수정] 확정된 키 이름으로 데이터 파싱
        user_id = request.data.get("user_id")
        key_attestation = request.data.get("key_attestation")
        owner_did_doc = request.data.get("owner_did_doc")

        # 1. 입력 값 기본 검증
        if not all([user_id, key_attestation, owner_did_doc]):
            return Response({"error": "Missing required fields: user_id, key_attestation, owner_did_doc are required."}, status=400)

        # JSON 문자열로 오는 경우를 대비한 처리 (프론트에서 객체로 보내면 실행되지 않음)
        if isinstance(owner_did_doc, str):
            try:
                owner_did_doc = json.loads(owner_did_doc)
            except Exception:
                return Response({"error": "Invalid owner_did_doc format. Must be a valid JSON."}, status=400)

        did = owner_did_doc.get("id")
        if not did:
            return Response({"error": "Missing 'id' field in DID document."}, status=400)

        # 2. Key Attestation 검증
        print(f"[DEBUG] 1/5: Key Attestation 검증 시작 (user_id: {user_id})")
        try:
            attested_public_key_multibase = verify_key_attestation(key_attestation)
            if not attested_public_key_multibase:
                 return Response({"error": "Key attestation verification failed."}, status=400)
        except Exception as e:
            return Response({"error": f"Invalid key attestation: {str(e)}"}, status=400)
        print("[DEBUG] 1/5: Key Attestation 검증 성공.")

        # 3. 공개키 비교
        print("[DEBUG] 2/5: 보증된 공개키와 DID 문서 공개키 비교 시작...")
        try:
            vm = owner_did_doc.get("verificationMethod", [{}])[0]
            doc_public_key_multibase = vm.get("publicKeyMultibase")
        except (IndexError, AttributeError):
             return Response({"error": "Invalid verificationMethod format in DID Document."}, status=400)

        if attested_public_key_multibase != doc_public_key_multibase:
            return Response({"error": "Public key in DID document does not match the attested public key."}, status=400)
        print("[DEBUG] 2/5: 공개키 일치 확인 완료.")

        # 4. DID 문서 서명 검증 (실제 운영 시 주석 해제)
        # print("[DEBUG] 3/5: DID 문서 서명 검증 시작...")
        # if not verify_did_proof(owner_did_doc):
        #     return Response({"error": "Invalid DID document signature."}, status=400)
        # print("[DEBUG] 3/5: DID 문서 서명 검증 성공.")

        # 5. 사용자 및 DID 중복 등록 체크
        print("[DEBUG] 4/5: 사용자 및 DID 중복 체크 시작...")
        
        # 5-1. [추가] DID 문자열 자체에 대한 중복 체크
        # 요청된 DID가 DB에 이미 존재하는지 확인
        if User.objects.filter(did=did).exists():
            return Response({"error": f"This DID '{did}' is already registered."}, status=409)

        # 5-2. 사용자 계정 유효성 및 중복 체크
        try:
            user = User.objects.get(pk=user_id)
        except User.DoesNotExist:
            return Response({"error": f"User with id '{user_id}' not found."}, status=404)
        
        # 이 사용자가 이미 다른 DID를 발급받았는지 확인
        if user.did:
            return Response({"error": "This user account already has a registered DID."}, status=409)

        # CI 값 존재 여부 등 기타 조건 확인
        if not user.processed_ci:
            return Response({"error": "User CI hash is missing. Prerequisite not met."}, status=400)
            
        print("[DEBUG] 4/5: 사용자 및 DID 중복 체크 완료.")

        # 6. 블록체인 등록 및 DB 저장 로직 (이하 동일)
        # 6. 블록체인 등록 및 DB 저장
        print("[DEBUG] 5/5: 블록체인 등록 절차 시작...")
        
        # 블록체인에 등록할 Invoked DID Document 생성 (서버가 보증)
        now_iso = timezone.now().strftime("%Y-%m-%dT%H:%M:%SZ")
        version_id = owner_did_doc.get("versionId", "1")
        key_id = vm.get("id")
        controller = owner_did_doc.get("controller", "")
        
        # [수정] 요청하신 필드 순서에 맞춰서 invoked_doc 딕셔너리 순서 조정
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
        print("[DEBUG] 5/5: 블록체인 등록 성공.")

        # DB 최종 저장
        user.did = did
        user.public_key = doc_public_key_multibase
        user.save()

        return Response({
            "message": "DID registered successfully",
            "invoked_did_doc": invoked_doc,
            "did": did,
            "initial_nonce": nonce
        }, status=201)
