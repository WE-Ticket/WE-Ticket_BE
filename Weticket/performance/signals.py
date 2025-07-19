from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import PerformanceSession, SeatPricing, Seat

@receiver(post_save, sender=SeatPricing)
def create_seats_when_both_grades_exist(sender, instance, created, **kwargs):
    if not created:
        return

    performance = instance.performance

    # 현재 공연의 모든 좌석 등급 확인
    existing_pricings = SeatPricing.objects.filter(performance=performance)
    grades = list(existing_pricings.values_list('seat_grade', flat=True))

    # VIP와 일반 둘 다 있어야 좌석 생성
    if 'VIP' in grades and '일반' in grades:
        # 이미 좌석이 생성된 경우 중복 방지
        if Seat.objects.filter(seat_pricing__performance=performance).exists():
            return

        sessions = PerformanceSession.objects.filter(performance=performance)
        seat_zones = ['1', '2', '3', '4']
        seat_numbers = [f"{row}{col}" for row in "ABCDEF" for col in range(1, 11)]

        # 가격 등급별 SeatPricing 매핑
        pricing_map = {sp.seat_grade: sp for sp in existing_pricings}

        seats_to_create = []
        for session in sessions:
            for zone in seat_zones:
                # 구역에 따라 가격 결정
                if zone in ['1', '2']:
                    seat_pricing = pricing_map['VIP']
                else:
                    seat_pricing = pricing_map['일반']

                for number in seat_numbers:
                    seat = Seat(
                        performance_session=session,
                        seat_pricing=seat_pricing,
                        seat_zone=zone,
                        seat_number=number,
                        reservation_status='available',
                    )
                    seats_to_create.append(seat)

        Seat.objects.bulk_create(seats_to_create)

