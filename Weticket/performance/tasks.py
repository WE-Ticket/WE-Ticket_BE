# tasks.py
from django_q.tasks import async_task
from django.utils import timezone
from .models import PerformanceSession
from Weticket.ticket.models import TicketOwnership

# ---------------------------
# 티켓 만료 처리
# ---------------------------
def expire_tickets():
    """
    티켓 만료 처리
    만료된 티켓의 예약 상태를 'expired'로 변경합니다.
    """
    now = timezone.now()
    expired_sessions = PerformanceSession.objects.filter(session_datetime__lt=now)

    updated = TicketOwnership.objects.filter(
        ticket__performance__session__in=expired_sessions,
        ticket_status__in=["pending", "transferring"]
    ).update(ticket_status="expired")

    return f"{updated} tickets이 만료되었습니다."