from django.contrib import admin
from .models import TransferTicket, TransferTracking

# Register your models here.

admin.site.register(TransferTicket)
admin.site.register(TransferTracking)