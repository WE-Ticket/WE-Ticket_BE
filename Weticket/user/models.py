from django.db import models
from django.utils import timezone

# Create your models here.

# 사용자
class User(models.Model):
    IDENTITY_VERIFICATION_METHOD = [
        ('none', 'none'),
        ('mobile_id', 'mobile_id'),
        ('general', 'general'),
    ]

    user_id = models.AutoField(primary_key=True, db_column='user_id')
    login_id = models.CharField(max_length=50, unique=True)
    login_password = models.CharField(max_length=50)
    identity_verification_method = models.CharField(
        max_length=20,
        choices=IDENTITY_VERIFICATION_METHOD,
        default='none'
    )
    last_verification_datetime = models.DateTimeField(null=True, blank=True)
    full_name = models.CharField(max_length=10, null=True, blank=True)
    birth_date = models.DateField(null=True, blank=True)
    phone_number = models.CharField(max_length=20, null=True, blank=True)
    push_notification_enabled = models.BooleanField(default=True)
    message_notification_enabled = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'users'

    def __str__(self):
        return self.login_id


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