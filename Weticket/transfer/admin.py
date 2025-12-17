from django.contrib import admin
from .models import TransferTicket, TransferTicketUniqueCode

# Register your models here.

admin.site.register(TransferTicket)
admin.site.register(TransferTicketUniqueCode)