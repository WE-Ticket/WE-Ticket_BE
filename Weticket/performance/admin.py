from django.contrib import admin
from .models import Performance, SeatPricing, Seat, PerformanceSession, Performer, PerformanceCast

# Register your models here.

admin.site.register(Performance)
admin.site.register(SeatPricing)
admin.site.register(Seat)
admin.site.register(PerformanceSession)
admin.site.register(Performer)
admin.site.register(PerformanceCast)