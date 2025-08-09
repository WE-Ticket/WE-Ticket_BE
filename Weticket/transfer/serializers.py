from rest_framework import serializers
from .models import TransferTicket, TransferTicketUniqueCode
from ticket.models import Ticket, TicketOwnership
from ticket.serializers import AbstractTicketInfoSerializer, AbstractTicketFullInfoSerializer, TicketFullInfoSerializer
from datetime import timedelta
from django.utils import timezone

class TransferTicketSerializer(serializers.ModelSerializer):
    class Meta:
        model = TransferTicket
        fields = '__all__'


class TransferTicketInfoSerializer(AbstractTicketInfoSerializer):
    class Meta(AbstractTicketInfoSerializer.Meta):
        model = TransferTicket
        fields = AbstractTicketInfoSerializer.Meta.fields + [
            'transfer_ticket_id',
            'transfer_ticket_price', # 양도 가격
            'created_datetime', # 양도 등록 일시
        ]

class TransferTicketFullInfoSerializer(AbstractTicketFullInfoSerializer):
    class Meta(AbstractTicketFullInfoSerializer.Meta):
        model = TransferTicket
        fields = AbstractTicketFullInfoSerializer.Meta.fields + [
            'transfer_ticket_id',
            'transfer_ticket_price', # 양도 가격
            'created_datetime', # 양도 등록 일시
        ]


class TransferTicketListItemSerializer(TransferTicketInfoSerializer):
    pass
    
class TransferTicketDetailSerializer(TransferTicketFullInfoSerializer):
    transfer_buyer_fee = serializers.SerializerMethodField()
    total_price = serializers.SerializerMethodField()
    
    class Meta(TransferTicketFullInfoSerializer.Meta):
        fields = TransferTicketFullInfoSerializer.Meta.fields + [
            'transfer_buyer_fee', # 양도티켓 구매자 수수료
            'total_price', # 최종 가격 (양도 가격 + 구매자 수수료)
        ]
    
    def get_transfer_buyer_fee(self, obj):
        return int(obj.transfer_ticket_price * 0.1) # 양도 구매자 수수료 10%
    
    def get_total_price(self, obj):
        return int(obj.transfer_ticket_price * 1.1) # 양도 구매자 수수료 10%
    

class TransferTicketUniqueCodeSerializer(serializers.ModelSerializer):
    expiry_datetime = serializers.SerializerMethodField()
    
    class Meta:
        model = TransferTicketUniqueCode
        fields = [
            'transfer_ticket',
            'temp_unique_code',
            'created_datetime',
            'expiry_datetime',
        ]
        
    def get_expiry_datetime(self, obj):
        return obj.created_datetime + timedelta(hours=24)


class MyRegisteredTransferTicketSerializer(TransferTicketFullInfoSerializer):
    transfer_seller_fee = serializers.SerializerMethodField()
    
    class Meta(TransferTicketFullInfoSerializer.Meta):
        fields = TransferTicketFullInfoSerializer.Meta.fields + [
            'transfer_seller_fee', # 양도티켓 판매자 수수료

            'is_public_transfer',
            'transfer_status',
            'finished_datetime', # 판매 완료 일시
        ]
    
    def get_transfer_seller_fee(self, obj):
        return int(obj.transfer_ticket_price * 0.1) # 양도 판매자 수수료 10%


class MyTransferableTicketSerializer(TicketFullInfoSerializer):
    is_registerable = serializers.SerializerMethodField()
    
    class Meta(TicketFullInfoSerializer.Meta):
        model = TicketOwnership
        fields = TicketFullInfoSerializer.Meta.fields + [
            'ticket_id',
            
            'is_registerable', # 공연 7일 전까지만 등록 가능
        ]
    
    def get_is_registerable(self, obj):
        session_datetime = self._session.session_datetime
        return (session_datetime - timedelta(days=7) > timezone.now()) # 공연 7일 전까지만 등록 가능


class TransferTicketRegisterSerializer(serializers.ModelSerializer):
    unique_code = serializers.SerializerMethodField()
    unique_code_created_datetime = serializers.SerializerMethodField()
    
    class Meta:
        model = TransferTicket
        fields = [
            "transfer_ticket_id",
            "transfer_status",
            "is_public_transfer",
            "transfer_ticket_price",
            "unique_code",
            "unique_code_created_datetime",
        ]
    
    def get_unique_code(self, obj):
        return self.context.get('unique_code')
    def get_unique_code_created_datetime(self, obj):
        return self.context.get('unique_code_created_datetime')

class TransferTicketProcessSerializer(serializers.ModelSerializer):
    buyer_payment = serializers.SerializerMethodField()
    seller_refund = serializers.SerializerMethodField()
    
    class Meta:
        model = TransferTicket
        fields = [
            'transfer_ticket_id',
            'transfer_ticket_price',
            'buyer_payment',
            'seller_refund',
            'finished_datetime',
            'transfer_status',
            'transaction_hash'
        ]
    
    # XXX: PG사 연결 후 수정
    def get_buyer_payment(self, obj):
        return None
    def get_seller_refund(self, obj):
        return None