from django.contrib import admin
from .models import User, UserAgreement, UserVerificationAttempt, PhoneVerification, Inquiry

# Register your models here.
admin.site.register(User)
#admin.site.register(AgencyUser)
admin.site.register(UserAgreement)
admin.site.register(UserVerificationAttempt)
admin.site.register(PhoneVerification)
admin.site.register(Inquiry)