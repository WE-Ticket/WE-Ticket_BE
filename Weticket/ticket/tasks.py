# tasks.py
from django_q.tasks import async_task
import traceback
from .models import Ticket
from .blockchain_service import mint_ticket

def mint_ticket_task(ticket_id, performance_id, session_id, seat_grade, seat_zone, seat_number, price, datetime_ts, auth_timestamp_ts, retries=0):
    """
    NFT 티켓 발행 작업
    Django Q는 Celery처럼 자동 재시도 기능이 없으므로 직접 구현
    """
    try:
        ticket = Ticket.objects.get(ticket_id=ticket_id)
        tx_hash, token_id = mint_ticket(
            performance_id,
            session_id,
            seat_grade,
            seat_zone,
            seat_number,
            price,
            datetime_ts,
            auth_timestamp_ts
        )
        ticket.transaction_hash = tx_hash
        ticket.nft_token_id = token_id
        ticket.nft_status = 'issued'
        ticket.save()
    except Exception as e:
        if retries < 3:
            # 재시도
            async_task(
                'ticket.tasks.mint_ticket_task',
                ticket_id, performance_id, session_id,
                seat_grade, seat_zone, seat_number,
                price, datetime_ts, auth_timestamp_ts,
                retries + 1
            )
        else:
            error_message = traceback.format_exc()
            print(f"[NFT 발행 최종 실패] 티켓ID: {ticket_id}\n{error_message}")