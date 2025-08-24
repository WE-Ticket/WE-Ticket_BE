# performance/management/commands/expire_tickets.py
from django.core.management.base import BaseCommand
from django.utils import timezone
from Weticket.ticket.models import TicketOwnership
from performance.models import PerformanceSession
import pytz

class Command(BaseCommand):
    help = "만료된 티켓 상태를 'expired'로 변경합니다."

    def handle(self, *args, **options):
        # KST timezone 설정
        kst = pytz.timezone('Asia/Seoul')
        
        # 현재 시간 KST 기준
        now_kst = timezone.now().astimezone(kst)
        self.stdout.write(f"[INFO] 현재 시간 (KST): {now_kst}")

        # 만료된 공연 조회 (KST 기준)
        expired_sessions = PerformanceSession.objects.filter(session_datetime__lt=now_kst)
        self.stdout.write(f"[INFO] 만료된 공연 수: {expired_sessions.count()}")

        # 만료 티켓 상태 변경
        updated = TicketOwnership.objects.filter(
            ticket__performance_session__in=expired_sessions,
            ticket_status__in=["pending", "transferring"]
        ).update(ticket_status="expired")

        self.stdout.write(self.style.SUCCESS(f"[SUCCESS] {updated} tickets이 만료되었습니다."))
