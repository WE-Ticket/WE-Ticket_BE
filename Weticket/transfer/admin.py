from django.contrib import admin
from .models import TransferTicket, TransferTracking, TransferTicketUniqueCode

# Register your models here.

admin.site.register(TransferTicket)
admin.site.register(TransferTracking)
admin.site.register(TransferTicketUniqueCode)