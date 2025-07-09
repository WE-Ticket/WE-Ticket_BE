from rest_framework import serializers
from .models import TransferTracking, TransferTicket

class TransferTrackingSerializer(serializers.ModelSerializer):
    class Meta:
        model = TransferTracking
        fields = '__all__'

class TransferTicketSerializer(serializers.ModelSerializer):
    class Meta:
        model = TransferTicket
        fields = '__all__'
