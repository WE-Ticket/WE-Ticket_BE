# performance/management/commands/expire_tickets.py
from django.core.management.base import BaseCommand
from django.utils import timezone
from Weticket.ticket.models import TicketOwnership
from performance.models import PerformanceSession

class Command(BaseCommand):
    help = "만료된 티켓 상태를 'expired'로 변경합니다."

    def handle(self, *args, **options):
        now = timezone.now()
        expired_sessions = PerformanceSession.objects.filter(session_datetime__lt=now)
        updated = TicketOwnership.objects.filter(
            ticket__performance__session__in=expired_sessions,
            ticket_status__in=["pending", "transferring"]
        ).update(ticket_status="expired")

        self.stdout.write(self.style.SUCCESS(f"{updated} tickets이 만료되었습니다."))