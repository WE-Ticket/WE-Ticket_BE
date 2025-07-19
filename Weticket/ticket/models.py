from django.db import models

# Create your models here.
class Ticket(models.Model):
    ###변경 및 추가된 필드###
    ticket_id = models.AutoField(primary_key=True, db_column='ticket_id')
    nft_token_id = models.PositiveBigIntegerField(null=True, blank=True) # NFT 토큰 ID
    #######################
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
    
    is_disabled = models.BooleanField(default=False)


    class Meta:
        db_table = 'tickets'
        unique_together = (('performance_session', 'user'))
        indexes = [
        ]

    def __str__(self):
        return str(self.ticket_id)