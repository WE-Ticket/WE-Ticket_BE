from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ('performance', '0001_initial'),
        ('user', '0001_initial'),
    ]

    operations = [
        migrations.CreateModel(
            name='Payment',
            fields=[
                ('payment_id', models.AutoField(db_column='payment_id', primary_key=True, serialize=False)),
                ('type', models.CharField(choices=[('buy_ticket', '티켓 구매'), ('cancel_ticket', '티켓 취소'), ('buy_transfer_ticket', '양도 구매'), ('sell_transfer_ticket', '양도 판매')], default='buy_ticket', max_length=35)),
                ('status', models.CharField(choices=[('in_progress', '대기 중'), ('completed', '완료')], default='completed', max_length=20)),
                ('payment_info', models.JSONField()),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to='user.user')),
            ],
            options={
                'db_table': 'payments',
            },
        ),
        migrations.CreateModel(
            name='Ticket',
            fields=[
                ('ticket_id', models.AutoField(db_column='ticket_id', primary_key=True, serialize=False)),
                ('nft_token_id', models.PositiveBigIntegerField(blank=True, null=True)),
                ('transaction_hash', models.CharField(blank=True, max_length=255, null=True)),
                ('nft_token_uri', models.URLField(blank=True, null=True)),
                ('nft_status', models.CharField(choices=[('pending', '발행 대기'), ('issued', '발행 완료'), ('failed', '발행 실패')], default='pending', max_length=20)),
                ('ticket_status', models.CharField(choices=[('pending', '입장 예정'), ('transferring', '양도 중'), ('completed', '사용 완료'), ('expired', '만료')], default='pending', max_length=20)),
                ('complete_datetime', models.DateTimeField(blank=True, null=True)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('is_disabled', models.BooleanField(default=False)),
                ('cancel_request_datetime', models.DateTimeField(blank=True, null=True)),
                ('cancel_request_reason', models.CharField(blank=True, max_length=100, null=True)),
                ('payment', models.ForeignKey(blank=True, db_column='payment_id', null=True, on_delete=django.db.models.deletion.CASCADE, related_name='ticket', to='ticket.payment')),
                ('performance_session', models.ForeignKey(db_column='performance_session_id', on_delete=django.db.models.deletion.CASCADE, to='performance.performancesession')),
                ('seat', models.ForeignKey(db_column='seat_id', on_delete=django.db.models.deletion.CASCADE, to='performance.seat')),
                ('user', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to='user.user')),
            ],
            options={
                'db_table': 'tickets',
                'unique_together': {('performance_session', 'user')},
            },
        ),
    ]
