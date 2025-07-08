from django.db import models
from django.contrib.auth import get_user_model
from performance.models import Performance

User = get_user_model()

class Report(models.Model):
    PROCESSING_STATUS_CHOICES = [
        ('received', 'received'),
        ('processing', 'processing'),
        ('completed', 'completed'),
        ('rejected', 'rejected'),
    ]

    reporter_user = models.ForeignKey(User, on_delete=models.CASCADE, db_column='reporter_user_id')
    performance_session = models.ForeignKey(
        'performance.PerformanceSession',
        on_delete=models.CASCADE,
        db_column='performance_session_id'
    )
    transfer_ticket = models.ForeignKey(
        'transfer.TransferTicket',
        on_delete=models.CASCADE,
        db_column='transfer_ticket_id'
    )
    report_date = models.DateTimeField(auto_now_add=True)
    report_content = models.TextField()
    processing_status = models.CharField(max_length=20, choices=PROCESSING_STATUS_CHOICES, default='received')

    class Meta:
        db_table = 'reports'

    def __str__(self):
        return f'Report by {self.reporter_user} on {self.report_date}'