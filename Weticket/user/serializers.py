from rest_framework import serializers
from .models import *
from ticket.models import *
from django.contrib.auth.hashers import make_password
from django.contrib.auth.hashers import check_password
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenRefreshView
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.tokens import RefreshToken
import uuid

class UserAgreementSerializer(serializers.Serializer):
    term_type = serializers.CharField(max_length=50)
    agreed = serializers.BooleanField()
    agreed_at = serializers.DateField(required=False)

    def create(self, validated_data):
        user = self.context["user"]
        agreement, _ = UserAgreement.objects.update_or_create(
            user=user,
            term_type=validated_data["term_type"],
            defaults={
                "agreed": validated_data.get("agreed", True),
                "agreed_at": timezone.now().date()
            }
        )
        return agreement


class SignUpSerializer(serializers.ModelSerializer):
    agreements = UserAgreementSerializer(many=True)

    class Meta:
        model = User
        fields = [
            'full_name',
            'login_id',
            'phone_number',
            'password',
            'agreements'
        ]
        extra_kwargs = {
            'password': {'write_only': True}
        }

    def validate(self, data):
        # 이름 + 휴대폰 번호 중복 회원 체크
        if User.objects.filter(full_name=data['full_name'], phone_number=data['phone_number']).exists():
            raise serializers.ValidationError("이미 가입된 회원입니다.")
        return data

    def create(self, validated_data):
        agreements_data = validated_data.pop('agreements', [])
        raw_password = validated_data.pop('password')
        encrypted_password = make_password(raw_password)
        user = User.objects.create(password=encrypted_password, **validated_data)

        for agreement in agreements_data:
            UserAgreement.objects.create(
                user=user,
                term_type=agreement.get('term_type'),
                agreed=agreement.get('agreed'),
                agreed_at=agreement.get('agreed_at')
            )

        return user

class LoginSerializer(serializers.Serializer):
    login_id = serializers.CharField()
    password = serializers.CharField()
    app_id = serializers.CharField()
    is_new_install = serializers.BooleanField()
    
    def validate(self, data):
        try:
            user = User.objects.get(login_id=data['login_id'])
        except User.DoesNotExist:
            raise serializers.ValidationError("존재하지 않는 아이디입니다.")

        if not check_password(data['password'], user.password):
            raise serializers.ValidationError("비밀번호가 일치하지 않습니다.")
        
        if user.is_deleted:
            raise serializers.ValidationError("탈퇴한 계정입니다.", code="forbidden")
        
        session_id = str(uuid.uuid4())
        user.current_session_id = session_id
        user.save(update_fields=["current_session_id"])

        refresh = RefreshToken.for_user(user)
        refresh["session_id"] = session_id
        access = refresh.access_token
        access["session_id"] = session_id

        self.user = user
        self.tokens = {
            "refresh": str(refresh),
            "access": str(access),
        }
        
        if not data['app_id']:
            raise serializers.ValidationError("필수 데이터 누락 (app_id)")
        
        return data

    def get_tokens(self):
        return self.tokens

class SingleSessionTokenRefreshSerializer(TokenRefreshSerializer):
    def validate(self, attrs):
        refresh = RefreshToken(attrs["refresh"])
        user_id = refresh["user_id"]
        token_session_id = refresh.get("session_id")

        user = User.objects.get(user_id=user_id)

        if not token_session_id or token_session_id != user.current_session_id:
            raise AuthenticationFailed("다른 기기에서 로그인되어 Refresh Token이 만료되었습니다.")

        return super().validate(attrs)

class SingleSessionTokenRefreshView(TokenRefreshView):
    serializer_class = SingleSessionTokenRefreshSerializer

class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = '__all__'

"""
class AgencyUserSerializer(serializers.ModelSerializer):
    class Meta:
        model = AgencyUser
        fields = '__all__'
"""
    
class DIDAuthSerializer(serializers.Serializer):
    did = serializers.CharField()
    key_id = serializers.CharField()
    nonce = serializers.CharField(required=False)

class RegisterDIDSerializer(serializers.Serializer):
    login_id = serializers.CharField()
    ownerDidDoc = serializers.JSONField()
