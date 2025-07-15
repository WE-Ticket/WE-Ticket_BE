from django.db import models

# Create your models here.
class Ticket(models.Model):
    nft_ticket_id = models.CharField(max_length=100, primary_key=True)
    user = models.ForeignKey('user.User', on_delete=models.SET_NULL, null=True, blank=True)
    transaction_hash = models.CharField(max_length=255, null=True, blank=True)
    nft_token_uri = models.URLField(null=True, blank=True)
    performance_session = models.ForeignKey(
        'performance.PerformanceSession',
        on_delete=models.CASCADE,
        db_column='performance_session_id'
    )
    seat = models.ForeignKey(
        'performance.Seat',
        on_delete=models.CASCADE,
        db_column='seat_id'
    )
    payment = models.ForeignKey('ticket.Payment', on_delete=models.CASCADE, db_column='payment_id', related_name='ticket', null=True, blank=True)

    NFT_STATUS_CHOICES = [
    ('pending', '발행 대기'),
    ('issued', '발행 완료'),
    ('failed', '발행 실패'),
    ]

    nft_status = models.CharField(
        max_length=20,
        choices=NFT_STATUS_CHOICES,
        default='pending',
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    is_disabled = models.BooleanField(default=False) # 예매 취소, 양도 완료 시 티켓 비활성화


    class Meta:
        db_table = 'tickets'
        unique_together = (('performance_session', 'seat'),)
        indexes = [
            models.Index(fields=['user'], name='idx_tickets_user'),
            models.Index(fields=['performance_session'], name='idx_tickets_perform_session'),
        ]

    def __str__(self):
        return self.nft_ticket_id

# 결제 및 환불 내역
class Payment(models.Model):
    TYPE_CHOICES = [
        ('buy_ticket', '티켓 구매'), # 결제
        ('cancel_ticket', '티켓 취소'), # 환불
        ('buy_transfer_ticket', '양도 구매'), # 결제
        ('sell_transfer_ticket', '양도 판매'), # 환불
    ]
    STATUS_CHOICES = [
        ('in_progress', '대기 중'),
        ('completed', '완료'),
    ]
    
    payment_id = models.AutoField(primary_key=True, db_column='payment_id')
    user = models.ForeignKey('user.User', on_delete=models.CASCADE)
    type = models.CharField(max_length=35, choices=TYPE_CHOICES, default='buy_ticket')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='completed')    
    payment_info = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'payments'

    def __str__(self):
        return f'{self.payment_id}'