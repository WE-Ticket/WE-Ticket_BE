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
    payment_info = models.JSONField(null=True, blank=True)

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