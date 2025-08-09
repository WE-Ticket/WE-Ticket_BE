from django.db import models
from ticket.models import Ticket, TicketOwnership
from django.core.validators import RegexValidator

class TransferTicket(models.Model):
    TRANSFER_STATUS_CHOICES = [
        ('pending', 'pending'),
        ('in_progress', 'in_progress'),
        ('completed', 'completed'),
        ('cancelled', 'cancelled'),
        ('expired', 'expired'), # 만료 (거래X지만 공연일 지남)
    ]
    transfer_ticket_id = models.AutoField(primary_key=True, db_column='transfer_ticket_id')
    ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE, related_name="transfer_tickets")
    ticket_ownership = models.OneToOneField(TicketOwnership, null=True, blank=True, on_delete=models.SET_NULL, related_name='transfer_ticket')
    
    from_user = models.ForeignKey('user.User', on_delete=models.CASCADE, related_name='from_user')
    to_user = models.ForeignKey('user.User', on_delete=models.CASCADE, related_name='to_user', null=True, blank=True)
    
    is_public_transfer = models.BooleanField(default=False)
    transfer_ticket_price = models.PositiveIntegerField()
    
    transfer_status = models.CharField(max_length=20, choices=TRANSFER_STATUS_CHOICES, default='pending')

    created_datetime = models.DateTimeField(auto_now_add=True)
    finished_datetime = models.DateTimeField(null=True, blank=True)
    transaction_hash = models.BinaryField(max_length=32, null=True, blank=True)

    class Meta:
        db_table = 'transfer_tickets'
        indexes = [
            models.Index(fields=['from_user'], name='idx_transfer_from_user'),
        ]

    def __str__(self):
        return f'{self.transfer_ticket_id} - TransferTicket {self.ticket} ({"public" if self.is_public_transfer else "private"}, {self.transfer_status})'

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