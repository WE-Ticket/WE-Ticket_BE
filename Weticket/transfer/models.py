from django.db import models
from django.contrib.auth import get_user_model
from ticket.models import Ticket

User = get_user_model()

class TransferTracking(models.Model):
    transfer_tracking_id = models.AutoField(primary_key=True, db_column='transfer_tracking_id')
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    recorded_datetime = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'transfer_tracking'
        
    def __str__(self):
        return f'{self.full_name} ({self.user_did})'


class TransferTicket(models.Model):
    TRANSFER_STATUS_CHOICES = [
        ('pending', 'pending'),
        ('in_progress', 'in_progress'),
        ('completed', 'completed'),
        ('cancelled', 'cancelled'),
    ]
    transfer_ticket_id = models.AutoField(primary_key=True, db_column='transfer_ticket_id')
    nft_ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE)
    temp_unique_number = models.IntegerField(unique=True)
    is_public_transfer = models.BooleanField(default=False)
    transfer_ticket_price = models.PositiveIntegerField()
    created_datetime = models.DateTimeField(auto_now_add=True)
    buyer_payment_info = models.JSONField(null=True, blank=True)
    refund_records = models.JSONField(null=True, blank=True)
    transfer_status = models.CharField(max_length=20, choices=TRANSFER_STATUS_CHOICES, default='pending')
    transaction_hash = models.BinaryField(max_length=32, null=True, blank=True)

    class Meta:
        db_table = 'transfer_tickets'
        unique_together = ('nft_ticket', 'temp_unique_number')
        indexes = [
            models.Index(fields=['nft_ticket'], name='idx_transfer_ticket_nft'),
        ]

    def __str__(self):
        return f'TransferTicket {self.temp_unique_number} for {self.nft_ticket_id}'
