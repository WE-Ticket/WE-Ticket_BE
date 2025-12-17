from django.db import models

# Create your models here.
# 티켓 정보
class Ticket(models.Model):
    ###변경 및 추가된 필드###
    ticket_id = models.AutoField(primary_key=True, db_column='ticket_id')
    nft_token_id = models.PositiveBigIntegerField(null=True, blank=True) # NFT 토큰 ID
    #######################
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
    
    class Meta:
        db_table = 'tickets'
        indexes = [
        ]

    def __str__(self):
        return str(self.ticket_id)


# 티켓 소유권
class TicketOwnership(models.Model):
    ticket_ownership_id = models.AutoField(primary_key=True, db_column='ticket_ownership_id')
    
    ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE)
    user = models.ForeignKey('user.User', on_delete=models.CASCADE)
    
    payment = models.ForeignKey('ticket.Payment', on_delete=models.SET_NULL, db_column='payment_id', null=True, blank=True)
    PAYMENT_TYPE_CHOICES = [
        ('buy_ticket', '티켓 구매'), # 결제
        # ('cancel_ticket', '티켓 취소'), # 환불
        ('buy_transfer_ticket', '양도 구매'), # 결제
        # ('sell_transfer_ticket', '양도 판매'), # 환불
    ]
    payment_type = models.CharField(max_length=35, choices=PAYMENT_TYPE_CHOICES, default='buy_ticket')

    TICKET_STATUS_CHOICES = [
        ('pending', '입장 예정'),
        ('transferring', '양도 중'),
        ('completed', '사용 완료'),
        ('expired', '만료'), # 만료 (사용X지만 공연일 지남)
    ]
    ticket_status = models.CharField(
        max_length=20,
        choices=TICKET_STATUS_CHOICES,
        default='pending',
    )
    complete_datetime = models.DateTimeField(null=True, blank=True) # 입장(사용 완료) 시각

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'ticket_ownerships'
        indexes = [
            models.Index(fields=['user'], name='idx_ownsership_user'),
            models.Index(fields=['ticket'], name='idx_ownsership_ticket'),
        ]

    def __str__(self):
        return f'{self.ticket_ownership_id} - ticket {self.ticket.ticket_id}, user {self.user.user_id}'


class TicketOwnershipHistory(models.Model):
    ticket_ownership_history_id = models.AutoField(primary_key=True, db_column='ticket_ownership_history_id')
    
    ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE)
    user = models.ForeignKey('user.User', on_delete=models.CASCADE)
    
    payment = models.ForeignKey('ticket.Payment', on_delete=models.SET_NULL, db_column='payment_id', null=True, blank=True)
    PAYMENT_TYPE_CHOICES = [
        # ('buy_ticket', '티켓 구매'), # 결제
        ('cancel_ticket', '티켓 취소'), # 환불
        # ('buy_transfer_ticket', '양도 구매'), # 결제
        ('sell_transfer_ticket', '양도 판매'), # 환불
    ]
    payment_type = models.CharField(max_length=35, choices=PAYMENT_TYPE_CHOICES, default='cancel_ticket')
    
    cancel_request_reason = models.CharField(max_length=100, null=True, blank=True)
    archived_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'ticket_ownership_historys'
        indexes = [
            models.Index(fields=['user'], name='idx_ownership_hist_user'),
            models.Index(fields=['ticket'], name='idx_ownsership_hist_ticket'),
        ]

    def __str__(self):
        return f'{self.ticket_ownership_history_id} - ticket {self.ticket.ticket_id}, user {self.user.user_id}'


# 결제 및 환불 내역
class Payment(models.Model):
    STATUS_CHOICES = [
        ('in_progress', '대기 중'),
        ('completed', '완료'),
    ]
    
    payment_id = models.AutoField(primary_key=True, db_column='payment_id')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='completed')    
    # payment_info = models.JSONField()
    payment_number = models.CharField(max_length=30, unique=True, null=True) # 원래는 null 불가인데 기존 DB에 반영하기 위해
    price = models.PositiveIntegerField(null=True)
    method = models.CharField(max_length=30, null=True)
    paid_at = models.DateTimeField(null=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'payments'
        indexes = [
            models.Index(fields=['created_at'], name='idx_payment_created_at'),
            models.Index(fields=['payment_number'], name='idx_payment_number'),
        ]

    def __str__(self):
        return f'{self.payment_id}'