# user/migrations/0007_merge_0005_0006.py

from django.db import migrations

class Migration(migrations.Migration):

    dependencies = [
        ('user', '0005_user_wallet_address'),
        ('user', '0006_user_ci_user_sex'),
    ]

    operations = [
        # 실제로는 병합만 하고 모델 변경은 없음
    ]
