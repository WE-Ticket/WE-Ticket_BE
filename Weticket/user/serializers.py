from rest_framework import serializers
from .models import *
from ticket.models import Ticket


TERM_TYPE_CHOICES = UserAgreement.TERM_TYPE_CHOICES
TERM_TYPE_KEYS = [choice[0] for choice in TERM_TYPE_CHOICES]

class UserAgreementSerializer(serializers.Serializer):
    termType = serializers.ChoiceField(choices=TERM_TYPE_CHOICES)
    agreed = serializers.BooleanField()
    agreedAt = serializers.DateField()

class SignUpSerializer(serializers.ModelSerializer):
    agreements = UserAgreementSerializer(many=True)

    class Meta:
        model = User
        fields = [
            'full_name',
            'login_id',
            'phone_number',
            'login_password',
            'agreements'
        ]
        extra_kwargs = {
            'login_password': {'write_only': True}
        }

    def validate(self, data):
        # 이름 + 휴대폰 번호 중복 회원 체크
        if User.objects.filter(full_name=data['full_name'], phone_number=data['phone_number']).exists():
            raise serializers.ValidationError("이미 가입된 회원입니다.")
        return data

    def create(self, validated_data):
        agreements_data = validated_data.pop('agreements')
        user = User.objects.create(**validated_data)

        for agreement in agreements_data:
            UserAgreement.objects.create(
                user=user,
                term_type=agreement['termType'],
                agreed=agreement['agreed'],
                agreed_at=agreement['agreedAt']
            )

        return user

class LoginSerializer(serializers.Serializer):
    login_id = serializers.CharField()
    login_password = serializers.CharField()

    def validate(self, data):
        try:
            user = User.objects.get(login_id=data['login_id'])
        except User.DoesNotExist:
            raise serializers.ValidationError("존재하지 않는 아이디입니다.")

        if user.login_password != data['login_password']:
            raise serializers.ValidationError("비밀번호가 일치하지 않습니다.")

        return data

class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = '__all__'

class AgencyUserSerializer(serializers.ModelSerializer):
    class Meta:
        model = AgencyUser
        fields = '__all__'

class MyPageSerializer(serializers.ModelSerializer):
    owned_tickets_count = serializers.SerializerMethodField()
    ticket_history_count = serializers.SerializerMethodField()
    
    class Meta:
        model = User
        fields = [
            'user_id',
            'profile_image', # 사용자 프로필 사진
            'full_name', # 사용자명 (DID 기반 실명 또는 닉네임) #XXX: 일단은 DB에 저장된 실명으로
            'identity_verification_method', # 인증 상태 (DID/일반/미인증)
            'owned_tickets_count', # 티켓 개수 (보유 이력 개수)
            'ticket_history_count', # 구매 이력 (전체 이력 개수)
        ]
    
    def get_owned_tickets_count(self, obj):
        owned_ticket_list = Ticket.objects.filter(
            user__user_id = obj.user_id,
            is_disabled = False # 현재 소유한 티켓만
        )
        return len(owned_ticket_list)
        
    def get_ticket_history_count(self, obj):
        touched_ticket_list = Ticket.objects.filter(
            user__user_id = obj.user_id # 현재 소유권과 상관없이, 사용자가 거쳐간 티켓
        )
        return len(touched_ticket_list)