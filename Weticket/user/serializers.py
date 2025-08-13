from rest_framework import serializers
from .models import *
from ticket.models import *
from django.contrib.auth.hashers import make_password
from django.contrib.auth.hashers import check_password
from rest_framework_simplejwt.tokens import RefreshToken

class UserAgreementSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserAgreement
        fields = ['term_type', 'agreed', 'agreed_at']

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

    def validate(self, data):
        try:
            user = User.objects.get(login_id=data['login_id'])
        except User.DoesNotExist:
            raise serializers.ValidationError("존재하지 않는 아이디입니다.")

        if not check_password(data['password'], user.password):
            raise serializers.ValidationError("비밀번호가 일치하지 않습니다.")
        
        if user.is_deleted:
            raise serializers.ValidationError("탈퇴한 계정입니다.", code="forbidden")
        self.user = user
        return data

    def get_tokens(self):
        refresh = RefreshToken.for_user(self.user)
        return {
            "refresh": str(refresh),
            "access": str(refresh.access_token),
        }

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