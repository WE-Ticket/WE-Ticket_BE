from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import TicketOwnership, Payment
import random
import json

@receiver(post_save, sender=TicketOwnership)
def create_payment_when_ticketownership_is_created(sender, instance, created, **kwargs):
    if not created:
        return
    
    ticket_ownership = instance
    
    # # 이미 payment가 생성된 경우 중복 방지
    if ticket_ownership.payment != None:
        return
    
    # payment 생성
    STATUS_CHOICES = [
        'in_progress', #'대기 중'
        'completed' #'완료'
    ]
    example_data = {
        "구매번호": "1234567890",
        "상품명": "(예시 데이터)",
        "구매자": ticket_ownership.user.full_name,
        "가격": ticket_ownership.ticket.seat.seat_pricing.price
    }
    
    payment = Payment.objects.create(
        user = ticket_ownership.user,
        status = random.choice(STATUS_CHOICES),
        payment_info = json.dumps(example_data, indent=2, ensure_ascii=False)
    )
    
    ticket_ownership.payment = payment
    ticket_ownership.save()
    return payment