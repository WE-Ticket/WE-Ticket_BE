from django.contrib import admin
from .models import *

# Register your models here.

admin.site.register(Ticket)
admin.site.register(TicketOwnership)
admin.site.register(TicketOwnershipHistory)
admin.site.register(Payment)