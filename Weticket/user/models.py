from django.db import models
from django.utils import timezone
from django.core.exceptions import ValidationError
from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin, BaseUserManager
class UserManager(BaseUserManager):
    def create_user(self, login_id, password=None, **extra_fields):
        if not login_id:
            raise ValueError('The login_id must be set')
        user = self.model(login_id=login_id, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, login_id, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('is_active', True)

        if extra_fields.get('is_staff') is not True:
            raise ValueError('Superuser must have is_staff=True.')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('Superuser must have is_superuser=True.')

        return self.create_user(login_id, password, **extra_fields)
# Create your models here.
IDENTITY_VERIFICATION_LEVEL = [
    ('none', 'none'), # 미인증
    ('general', 'general'), # 일반 인증
    ('mobile_id', 'mobile_id'), # 완전 인증 (mobile_id_totally)
]

# 사용자
class User(AbstractBaseUser, PermissionsMixin):
    user_id = models.AutoField(primary_key=True, db_column='user_id')
    login_id = models.CharField(max_length=50, unique=True) 
    # 기본 AbstractUser에 username, password, email, first_name, last_name, is_staff, is_active, last_login 등 있음
    # login_id 대신 username 사용하거나, username 필드 재정의 가능
    # 예를 들어 login_id 필드를 username 필드로 덮어쓰기 가능 (선택)

    did = models.CharField(max_length=255, unique=True, null=True, blank=True)
    public_key = models.TextField(null=True, blank=True)
    
    app_id = models.CharField(max_length=60, null=True, blank=True) # 앱 재설치 식별용
    
    # 본인인증
    verification_level = models.CharField(
        max_length=20,
        choices=IDENTITY_VERIFICATION_LEVEL,
        default='none'
    )
    last_verification_datetime = models.DateTimeField(null=True, blank=True)
    processed_ci = models.CharField(max_length=100, unique=True, null=True, blank=True)
    full_name = models.CharField(max_length=10, null=True, blank=True)
    phone_number = models.CharField(max_length=20, null=True, blank=True)
    birth_date = models.DateField(null=True, blank=True)
    SEX = [
        ('F', '여성'),
        ('M', '남성'),
    ]
    sex = models.CharField(max_length=3, choices=SEX, null=True, blank=True)
    address = models.CharField(max_length=50, null=True, blank=True)
    
    is_staff = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    is_superuser = models.BooleanField(default=False)

    push_notification_enabled = models.BooleanField(default=True)
    message_notification_enabled = models.BooleanField(default=True)

    profile_image = models.URLField(blank=True, null=True)
    wallet_address = models.CharField(max_length=42, blank=True, null=True)
    current_session_id = models.CharField(max_length=255, null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    is_deleted = models.BooleanField(default=False)
    deleted_at = models.DateTimeField(null=True, blank=True)
    objects = UserManager()
    USERNAME_FIELD = 'login_id'
    REQUIRED_FIELDS = []

    # id 대신 user_id 참조용 프로퍼티 (optional)
    @property
    def id(self):
        return self.user_id

    def soft_delete(self):
        self.is_deleted = True
        self.deleted_at = timezone.now()
        self.save()
    
    class Meta:
        db_table = 'users'

    def __str__(self):
        return f"{self.user_id} - {self.login_id}" 

    
# 인증 시도
class UserVerificationAttempt(models.Model):
    verification_attempt_id = models.AutoField(primary_key=True, db_column='verification_attempt_id')
    user = models.ForeignKey(User, on_delete=models.CASCADE, db_column='user_id')
    
    verification_datetime = models.DateTimeField(default=timezone.now)
    # verification_method = models.CharField(max_length=50)
    prev_verification_level = models.CharField( # 인증 등급 (전)
        max_length=20,
        choices=IDENTITY_VERIFICATION_LEVEL,
        default='none'
    )
    next_verification_level = models.CharField( # 인증 등급 (후) - 실제 성공 여부와 상관없이 성공했을 때 바뀔 인증 등급 저장
        max_length=20,
        choices=IDENTITY_VERIFICATION_LEVEL,
        default='none'
    )
    is_successful = models.BooleanField(default=True)
        
    class Meta:
        db_table = 'user_verification_attempts'

    def __str__(self):
        return f'{self.verification_attempt_id} - attempt by user {self.user.user_id}'
    
class UserAgreement(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='agreements')
    term_type = models.CharField(max_length=50)
    agreed = models.BooleanField(default=False)
    agreed_at = models.DateField()

    class Meta:
        db_table = 'user_agreements'
        unique_together = ('user', 'term_type')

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
        return f"{self.agency_user_id} - {self.login_id}"


class PhoneVerification(models.Model):
    phone_number = models.CharField(max_length=20)
    code = models.CharField(max_length=6)
    expires_at = models.DateTimeField()
    login_id_verified = models.BooleanField(default=False)

    def is_valid(self, code):
        return self.code == code and timezone.now() <= self.expires_at


class Inquiry(models.Model):
    inquiry_id = models.AutoField(primary_key=True, db_column='inquiry_id')
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='inquiries')
    inquiry_title = inquiry_title = models.CharField(max_length=200, null=True, blank=True) # 문의 제목
    inquiry_contents = models.TextField() # 문의 내용
    created_at = models.DateTimeField(default=timezone.now)
    
    class Meta:
        db_table = 'inquiries'

    def __str__(self):
        return f"{self.inquiry_id} - user: {self.user.user_id}"