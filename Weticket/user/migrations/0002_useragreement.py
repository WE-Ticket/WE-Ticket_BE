from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('user', '0001_initial'),
    ]

    operations = [
        migrations.AlterField(
            model_name='user',
            name='profile_image',
            field=models.URLField(blank=True, null=True),
        ),
        migrations.CreateModel(
            name='UserAgreement',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('term_type', models.CharField(choices=[('SERVICE_TERMS', '서비스 이용약관'), ('PRIVACY_POLICY', '개인정보 처리방침')], max_length=50)),
                ('agreed', models.BooleanField(default=False)),
                ('agreed_at', models.DateField()),
                ('user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='agreements', to='user.user')),
            ],
            options={
                'db_table': 'user_agreements',
                'unique_together': {('user', 'term_type')},
            },
        ),
    ]
