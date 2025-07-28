from django.db import models
from ticket.models import Ticket
from django.core.validators import RegexValidator

class TransferTracking(models.Model):
    transfer_tracking_id = models.AutoField(primary_key=True, db_column='transfer_tracking_id')
    user = models.ForeignKey('user.User', on_delete=models.SET_NULL, null=True, blank=True)
    
    address = models.CharField(max_length=50)
    #XXX: 수집하되 DB에 저장 안 함: 신분증 사본, 생체인증 해시

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'transfer_tracking'
        
    def __str__(self):
        return f'{self.transfer_tracking_id}'
        # return f'{self.full_name} ({self.user_did})'


class TransferTicket(models.Model):
    TRANSFER_STATUS_CHOICES = [
        ('pending', 'pending'),
        ('in_progress', 'in_progress'),
        ('completed', 'completed'),
        ('cancelled', 'cancelled'),
        ('expired', 'expired'), # 만료 (거래X지만 공연일 지남)
    ]
    transfer_ticket_id = models.AutoField(primary_key=True, db_column='transfer_ticket_id')
    nft_ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE, related_name="transfer_tickets")
    is_public_transfer = models.BooleanField(default=False)
    transfer_ticket_price = models.PositiveIntegerField()
    created_datetime = models.DateTimeField(auto_now_add=True)
    buyer_payment = models.ForeignKey('ticket.Payment', on_delete=models.SET_NULL, db_column='buyer_payment_id', related_name='buyer_transferticket', null=True, blank=True)
    seller_refund = models.ForeignKey('ticket.Payment', on_delete=models.SET_NULL, db_column='seller_refund_id', related_name='seller_transferticket', null=True, blank=True)
    finished_datetime = models.DateTimeField(null=True, blank=True)
    transfer_status = models.CharField(max_length=20, choices=TRANSFER_STATUS_CHOICES, default='pending')
    transaction_hash = models.BinaryField(max_length=32, null=True, blank=True)

    class Meta:
        db_table = 'transfer_tickets'
        indexes = [
            models.Index(fields=['nft_ticket'], name='idx_transfer_ticket_nft'),
        ]

    def __str__(self):
        return f'{self.transfer_ticket_id} - TransferTicket {self.nft_ticket} ({"public" if self.is_public_transfer else "private"}, {self.transfer_status})'

class TransferTicketUniqueCode(models.Model):
    unique_code_id = models.AutoField(primary_key=True, db_column='unique_code_id')
    transfer_ticket = models.ForeignKey(TransferTicket, on_delete=models.CASCADE)
    temp_unique_code = models.CharField(
        max_length=16,
        unique=True,
        validators=[
            RegexValidator(
                regex=r'^[A-Z]{16}$',
                message='16자리 대문자 알파벳'
            )
        ]
    )
    created_datetime = models.DateTimeField(auto_now_add=True)
    is_replaced_by_new_code = models.BooleanField(default=False)
    
    class Meta:
        db_table = 'transfer_tickets_unique_code'
        indexes = [
            models.Index(fields=['transfer_ticket'], name='idx_transfer_ticket'),
            models.Index(fields=['temp_unique_code'], name='idx_temp_unique_code'),
        ]
        
    def __str__(self):
        return f'{self.unique_code_id} - {self.temp_unique_code}{" (replaced)" if self.is_replaced_by_new_code else ""} --> TransferTicket {self.transfer_ticket.transfer_ticket_id} ({"public" if self.transfer_ticket.is_public_transfer else "private"})'