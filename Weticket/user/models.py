from django.db import models
from django.utils import timezone
from django.core.exceptions import ValidationError

# Create your models here.
IDENTITY_VERIFICATION_LEVEL = [
    ('none', 'none'), # 미인증
    ('general', 'general'), # 일반 인증
    ('mobile_id', 'mobile_id'), # 모바일 신분증 인증
    ('mobile_id_totally', 'mobile_id_totally'), # 완전 인증
]

# 사용자
class User(models.Model):
    AGREEMENT_TYPE_CHOICES = [
        ('terms_of_service', '이용약관'),
        ('privacy_policy', '개인정보처리방침'),
        # 향후 필요시 추가
        # ('marketing', '마케팅 수신 동의'),
    ]
    SEX = [
        ('F', '여성'),
        ('M', '남성'),
    ]

    AGREEMENT_TYPE_KEYS = [choice[0] for choice in AGREEMENT_TYPE_CHOICES]

    user_id = models.AutoField(primary_key=True, db_column='user_id')
    login_id = models.CharField(max_length=50, unique=True)
    login_password = models.CharField(max_length=50)
    verification_level = models.CharField( # 인증 등급
        max_length=20,
        choices=IDENTITY_VERIFICATION_LEVEL,
        default='none'
    )
    # 필수 수집 정보
    ci = models.CharField(max_length=100, null=True, blank=True)
    full_name = models.CharField(max_length=10, null=True, blank=True)
    phone_number = models.CharField(max_length=20, null=True, blank=True)
    last_verification_datetime = models.DateTimeField(null=True, blank=True)
    # 선택 수집 정보
    birth_date = models.DateField(null=True, blank=True)
    sex = models.CharField(max_length=3, choices=SEX, null=True, blank=True)
    
    push_notification_enabled = models.BooleanField(default=True)
    message_notification_enabled = models.BooleanField(default=True)

    profile_image = models.TextField(null=True, blank=True)
    wallet_address = models.CharField(max_length=42, blank=True, null=True) # 블록체인 지갑 주소 추가
    
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'users'

    def __str__(self):
        return self.login_id
    
# 인증 시도
class UserVerificationAttempt(models.Model):
    verification_attempt_id = models.AutoField(primary_key=True, db_column='verification_attempt_id')
    user = models.ForeignKey(User, on_delete=models.CASCADE, db_column='user_id')
    
    verification_datetime = models.DateTimeField(default=timezone.now)
    verification_method = models.CharField(max_length=50)
    prev_verification_level = models.CharField( # 인증 등급 (시도 전)
        max_length=20,
        choices=IDENTITY_VERIFICATION_LEVEL,
        default='none'
    )
    new_verification_level = models.CharField( # 인증 등급 (시도 후)
        max_length=20,
        choices=IDENTITY_VERIFICATION_LEVEL,
        default='none'
    )
    is_successful = models.BooleanField(default=True)
        
    class Meta:
        db_table = 'user_verification_attempts'

    def __str__(self):
        return f'attempt by user {self.user.user_id}'
    
class UserAgreement(models.Model):
    TERM_TYPE_CHOICES = [
        ('SERVICE_TERMS', '서비스 이용약관'),
        ('PRIVACY_POLICY', '개인정보 처리방침'),
        # 필요한 항목은 여기 추가 가능
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='agreements')
    term_type = models.CharField(max_length=50, choices=TERM_TYPE_CHOICES)
    agreed = models.BooleanField(default=False)
    agreed_at = models.DateField()

    @classmethod
    def get_term_type_keys(cls):
        return [key for key, _ in cls.TERM_TYPE_CHOICES]

    class Meta:
        db_table = 'user_agreements'
        unique_together = ('user', 'term_type')  # 사용자당 약관 1개만 저장되도록

    def __str__(self):
        return f"{self.user.login_id} - {self.term_type} ({'동의' if self.agreed else '비동의'})"


# 기획사측 공연 관리자
class AgencyUser(models.Model):
    agency_user_id = models.AutoField(primary_key=True, db_column='agency_user_id')
    login_id = models.CharField(max_length=50, unique=True)
    login_password = models.CharField(max_length=50)
    managed_performance = models.ForeignKey(
        'performance.Performance',
        on_delete=models.CASCADE,
        db_column='managed_performance_id'
    )

    class Meta:
        db_table = 'agency_users'

    def __str__(self):
        return self.login_id