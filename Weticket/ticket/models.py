from django.db import models
from django.contrib.auth import get_user_model

# Create your models here.
User = get_user_model()

class Ticket(models.Model):
    nft_ticket_id = models.CharField(max_length=100, primary_key=True)
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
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
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'tickets'
        unique_together = (('nft_ticket_id', 'performance_session'),)
        indexes = [
            models.Index(fields=['user'], name='idx_tickets_user'),
            models.Index(fields=['performance_session'], name='idx_tickets_perform_session'),
        ]

    def __str__(self):
        return self.nft_ticket_id