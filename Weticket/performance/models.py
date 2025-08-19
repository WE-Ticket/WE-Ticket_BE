from django.db import models
from django.utils import timezone

# 공연
class Performance(models.Model):
    AGE_RATING = [
        ("전체관람가", "전체관람가"),
        ("7세이상", "7세이상"),
        ("12세이상", "12세이상"),
        ("15세이상", "15세이상"),
        ("청소년 관람불가", "청소년 관람불가"),
    ]

    GENRE = [
        ("뮤지컬", "뮤지컬"),
        ("연극", "연극"),
        ("콘서트", "콘서트"),
        ("클래식", "클래식"),
        ("무용", "무용"),
        ("국악", "국악"),
        ("기타", "기타"),
    ]
    performance_id = models.AutoField(primary_key=True, db_column='performance_id')
    title = models.CharField(max_length=200)
    start_date = models.DateField()
    end_date = models.DateField()
    runtime = models.PositiveIntegerField(help_text="관람시간 (분 단위)")
    age_rating = models.CharField(max_length=20, choices=AGE_RATING)
    genre = models.CharField(max_length=20, choices=GENRE)

    venue_name = models.CharField(max_length=150)
    venue_location = models.CharField(max_length=300)

    main_image = models.URLField(blank=True, null=True)
    detail_images = models.JSONField(default=list, blank=True)


    performer = models.ForeignKey(
        'Performer',
        on_delete=models.CASCADE,
        null=True, # 데이터 채운 후 false로 변경 필요
        db_column='performer_id',
    )
    agency_name = models.CharField(max_length=100)
    ticket_open_datetime = models.DateTimeField()

    is_hot = models.BooleanField(default=False)
    tags = models.JSONField(default=list, blank=True)

    @property
    def is_ticket_open(self):
        return self.ticket_open_datetime <= timezone.now()

    def is_sold_out(self):
        # 좌석 중 하나라도 'available'이면 솔드아웃 아님
        available_count = Seat.objects.filter(
            seat_pricing__performance=self,
            reservation_status='available'
        ).count()
        return available_count == 0
    
    def save(self, *args, **kwargs):
        if isinstance(self.main_image, bytes):
            self.main_image = self.main_image.decode('utf-8')
        if isinstance(self.detail_images, list):
            self.detail_images = [
                img.decode('utf-8') if isinstance(img, bytes) else img
                for img in self.detail_images
            ]
        super().save(*args, **kwargs)

    class Meta:
        db_table = 'performances'
        indexes = [
            models.Index(fields=['start_date', 'end_date'], name='idx_performances_date'),
        ]

    def __str__(self):
        return f"{self.performance_id} - {self.title}"

# 공연 및 좌석 등급별 가격
class SeatPricing(models.Model):
    SEAT_GRADE = [
        ('VIP', 'VIP'),
        ('일반', '일반')
    ]
    seat_pricing_id = models.AutoField(primary_key=True, db_column='seat_pricing_id')
    performance = models.ForeignKey(
        Performance, 
        on_delete=models.CASCADE,
        db_column='performance_id')
    seat_grade = models.CharField(
        max_length=10,
        choices=SEAT_GRADE,
        db_column='seat_grade'
    )
    price = models.PositiveIntegerField()

    class Meta:
        db_table = 'seat_pricing'
        unique_together = ('performance', 'seat_grade')
        indexes = [
            models.Index(fields=['performance', 'seat_grade'], name='idx_seat_pricing_perform_grade'),
        ]

    def __str__(self):
        return f'{self.seat_pricing_id} - {self.performance.title} - {self.seat_grade}: {self.price}원'


# 공연별 좌석
class Seat(models.Model):
    RESERVATION_STATUS = [
        ('available', 'available'),
        ('reserved', 'reserved'),
        ('sold', 'sold'),
    ]
    SEAT_ZONE_CHOICES = [
        ('1', '구역 1'),
        ('2', '구역 2'),
        ('3', '구역 3'),
        ('4', '구역 4'),
        ('5', '구역 5'),
        ('6', '구역 6'),
        ('7', '구역 7'),
        ('8', '구역 8'),
        ('9', '구역 9'),
        ('10', '구역 10'),
        ('11', '구역 11'),
        ('12', '구역 12'),
        ('13', '구역 13'),
        ('14', '구역 14'),
        ('15', '구역 15'),
        ('F1', '구역 F1'),
        ('F2', '구역 F2'),
        ('F3', '구역 F3'),
        ('F4', '구역 F4'),
    ]
    # A1 ~ H15까지 좌석 번호
    SEAT_NUMBER_CHOICES = [
        (f"{row}{col}", f"{row}{col}")
        for row in "ABCDEFGH"
        for col in range(1, 16)
    ]
    seat_id = models.AutoField(primary_key=True, db_column='seat_id')
    performance_session = models.ForeignKey(
        'PerformanceSession',
        on_delete=models.CASCADE,
        null=True,  # 기존 데이터가 있으면 null 허용
        blank=True,
        db_column='performance_session_id',
    )
    seat_pricing = models.ForeignKey(
        SeatPricing,
        on_delete=models.CASCADE,
        db_column='seat_pricing_id',
    )
    seat_zone = models.CharField(
        max_length=10,
        choices=SEAT_ZONE_CHOICES,
        default='1'
    )
    seat_number = models.CharField(
        max_length=3,
        choices=SEAT_NUMBER_CHOICES
    )
    reservation_status = models.CharField(
        max_length=10,
        choices=RESERVATION_STATUS,
        default='available'
    )

    class Meta:
        db_table = 'seats'
        indexes = [
            models.Index(fields=['seat_pricing'], name='idx_seat_seat_pricing'),
        ]

    def __str__(self):
        return f'{self.seat_id} - {self.seat_pricing.performance.title} - {self.seat_number}'
    

# 공연 회차
class PerformanceSession(models.Model):
    performance_session_id = models.AutoField(primary_key=True, db_column='performance_session_id')
    performance = models.ForeignKey(
        'Performance',
        on_delete=models.CASCADE,
        db_column='performance_id'
    )
    session_datetime = models.DateTimeField()
    validator_auth_code = models.CharField(max_length=50, null=True, blank=True)

    class Meta:
        db_table = 'performance_sessions'
        unique_together = (('performance', 'session_datetime'),)
        indexes = [
            models.Index(fields=['performance'], name='idx_sessions_performance'),
            models.Index(fields=['session_datetime'], name='idx_sessions_session_datetime'),
        ]

    def __str__(self):
        return f'{self.performance_session_id} - {self.performance.title} - {self.session_datetime}'

# 출연자
class Performer(models.Model):
    performer_id = models.AutoField(primary_key=True, db_column='performer_id')
    performer_name = models.CharField(max_length=100)
    profile_image = models.URLField(blank=True, null=True)

    class Meta:
        db_table = 'performers'

    def __str__(self):
        return f"{self.performer_id} - {self.performer_name}"

# 공연 회차별 출연진
class PerformanceCast(models.Model):
    performance_cast_id = models.AutoField(primary_key=True, db_column='performance_cast_id')
    performance_session = models.ForeignKey(
        PerformanceSession,         
        on_delete=models.CASCADE,
        db_column='performance_session_id'
    )
    performer = models.ForeignKey(
        Performer,
        on_delete=models.CASCADE,
        db_column='performer_id'
    )

    class Meta:
        db_table = 'performance_cast'
        unique_together = (('performance_session', 'performer'),)
        indexes = [
            models.Index(fields=['performance_session'], name='idx_cast_performance_session'),
        ]

    def __str__(self):
        return f'{self.performance_cast_id} - {self.performance_session.performance.title} - {self.performance_session.session_datetime} - {self.performer.performer_name}'
