from django.shortcuts import render, get_object_or_404
from rest_framework import views, status
from rest_framework.response import Response
from .serializers import *
from .models import *
from user.models import User, UserVerificationAttempt
from django.utils import timezone
from django.db.models import Exists, OuterRef, F
from rest_framework.pagination import PageNumberPagination
from datetime import timedelta, datetime
import string
import random
from django.utils.dateparse import parse_date
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
from ticket.blockchain_service import transfer_ticket_process
import os
# Create your views here.
def create_unique_code():
    """16자리 대문자 알파벳 고유번호 생성"""
    while True:
        unique_code = ''.join(random.choices(string.ascii_uppercase, k=16))
        # 중복 확인
        if not TransferTicketUniqueCode.objects.filter(temp_unique_code=unique_code).exists():
            return unique_code

def generate_unique_code(transfer_ticket_id:int):
    """주어진 양도 티켓의 고유번호 발급"""
    # 기존 고유번호 있으면 비활성화
    old_unique_code_data = TransferTicketUniqueCode.objects.filter(
                transfer_ticket=transfer_ticket_id
                ).order_by('-created_datetime').first() # 가장 마지막에 생성된 데이터
    if old_unique_code_data:
        old_unique_code_data.is_replaced_by_new_code = True
        old_unique_code_data.save()
    
    # 새 고유번호 발급
    new_unique_code_data = TransferTicketUniqueCode.objects.create(
        transfer_ticket_id = int(transfer_ticket_id), # 이미 int지만 API output에서도 string 말고 int로 인식되도록 형변환
        temp_unique_code = create_unique_code()
    )
    new_unique_code_data.save()
    return new_unique_code_data

class TransferTicketListPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = 'page_size'
    max_page_size = 20
    
class TransferTicketList(views.APIView):
    """
    양도 가능한 공개 티켓 전체 리스트 (공연 필터 가능)
    """
    pagination_class = TransferTicketListPagination
    serializer_class = TransferTicketListItemSerializer
    
    def get(self, request, format=None):
        performance_id = request.query_params.get('performance_id', None)
        
        queryset = TransferTicket.objects.filter(
            is_public_transfer=True,
            transfer_status='pending'
        ).annotate(
            performance_id=F('nft_ticket__performance_session__performance')
        )
        
        if performance_id:
            queryset = queryset.filter(performance_id=performance_id)

        paginator = self.pagination_class()
        page = paginator.paginate_queryset(queryset, request)
        serializer = self.serializer_class(page, many=True)
        return paginator.get_paginated_response(serializer.data)
    
class TransferTicketDetailView(views.APIView):
    """
    티켓 세부 정보 조회 (공개/비공개 모두)
    """
    def get(self, request, transfer_ticket_id, format=None):
        transfer_ticket = get_object_or_404(TransferTicket, transfer_ticket_id=transfer_ticket_id)
        
        # 양도 가능한 상태가 아니면 403_FORBIDDEN 반환
        if transfer_ticket.transfer_status != 'pending':
            return Response(
                {
                    'error': 'Transfer not available (status is not pending)',
                    'transfer_status': transfer_ticket.transfer_status
                },
                status=status.HTTP_403_FORBIDDEN
            )
        
        serializer = TransferTicketDetailSerializer(transfer_ticket)
        data = serializer.data
        
        return Response(data, status=status.HTTP_200_OK)

class PrivateTransferTicketLookupView(views.APIView):
    """
    고유번호로 비공개 양도 id 조회
    """
    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "temp_unique_code": openapi.Schema(type=openapi.TYPE_STRING),
            },
            required=["temp_unique_code"],
            example={"temp_unique_code":'AAAAAAAAAAAAAAAA'}
        )
    )
    def post(self, request, format=None):
        temp_unique_code = request.data.get('temp_unique_code')
        unique_code_data = get_object_or_404(TransferTicketUniqueCode, temp_unique_code=temp_unique_code)
        transfer_ticket = unique_code_data.transfer_ticket
        
        created_datetime = unique_code_data.created_datetime
        expiry_datetime = created_datetime + timedelta(hours=24)
        
        # 양도 티켓이 있지만, 공개 티켓이거나 양도 불가능하면 403_FORBIDDEN 반환
        if transfer_ticket.is_public_transfer or transfer_ticket.transfer_status != 'pending':
            return Response(
                {
                    'error': 'Transfer not available ' + ('(public)' if transfer_ticket.is_public_transfer else '(status is not pending)'),
                    'is_public_transfer': transfer_ticket.is_public_transfer,
                    'transfer_status': transfer_ticket.transfer_status
                },
                status=status.HTTP_403_FORBIDDEN
            )
        
        # 고유번호가 만료되거나, 재발급으로 대체된 기존 번호인 경우 410_GONE 반환
        if timezone.now() > expiry_datetime or unique_code_data.is_replaced_by_new_code:
            return Response(
                {
                    'error': 'Unique code has expired ' + ('(timeover)' if timezone.now() > expiry_datetime else '(replaced by new code)'),
                    'expiry_datetime': expiry_datetime,
                    'replaced_by_new_code': unique_code_data.is_replaced_by_new_code
                },
                status=status.HTTP_410_GONE
            )
        
        # 정상적으로 조회 (transfer_ticket_id 반환)
        return Response({"transfer_ticket_id": transfer_ticket.transfer_ticket_id}, status=status.HTTP_200_OK)
    
class TransferTicketUniqueCodeLookupView(views.APIView):
    """
    고유번호 조회
    """
    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "transfer_ticket_id": openapi.Schema(type=openapi.TYPE_INTEGER),
            },
            required=["transfer_ticket_id"],
            example={"transfer_ticket_id":1}
        )
    )
    def post(self, request, format=None):
        transfer_ticket_id = request.data.get('transfer_ticket_id')
        unique_code_data = TransferTicketUniqueCode.objects.filter(
            transfer_ticket=transfer_ticket_id
            ).order_by('-created_datetime').first() # 가장 마지막에 생성된 데이터
        
        # 고유번호 데이터 없으면 404_NOT_FOUND 반환
        if not unique_code_data:
            return Response(
                {'error': 'No unique code found for this transfer ticket', 'transfer_ticket_id': transfer_ticket_id},
                status=status.HTTP_404_NOT_FOUND
            )
        
        serializer = TransferTicketUniqueCodeSerializer(unique_code_data)
        data = serializer.data
                
        # 고유번호가 있지만, 사용 불가능한 경우 410_GONE 반환
        expiry_datetime = data['expiry_datetime']
        if timezone.now() > expiry_datetime or unique_code_data.is_replaced_by_new_code: # 만료됐거나, 재발급 과정 오류
            return Response(
                {
                    'error': 'Unique code has expired ' + ('(timeover)' if timezone.now() > expiry_datetime else '(replaced by new code)'),
                    'expiry_datetime': expiry_datetime,
                    'replaced_by_new_code': unique_code_data.is_replaced_by_new_code
                },
                status=status.HTTP_410_GONE
            )
            
        return Response(data, status=status.HTTP_200_OK)
    
class TransferTicketUniqueCodeRegeneratorView(views.APIView):
    """
    고유번호 재발급
    """
    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "transfer_ticket_id": openapi.Schema(type=openapi.TYPE_INTEGER),
            },
            required=["transfer_ticket_id"],
            example={"transfer_ticket_id":1}
        )
    )
    def post(self, request, format=None):
        transfer_ticket_id = request.data.get('transfer_ticket_id')
        new_unique_code_data = generate_unique_code(transfer_ticket_id)
        
        serializer = TransferTicketUniqueCodeSerializer(new_unique_code_data)
        data = serializer.data
        return Response(data, status=status.HTTP_200_OK)
        

class MyRegisteredTransferTicketView(views.APIView):
    """
    양도 등록한 내 티켓 리스트 조회 (기간 필터)
    """
    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "user_id": openapi.Schema(type=openapi.TYPE_INTEGER),
                "start_date": openapi.Schema(type=openapi.TYPE_STRING),
                "end_date": openapi.Schema(type=openapi.TYPE_STRING),
            },
            required=["user_id"],
            example={"user_id":1, "start_date":"2025-07-20", "end_date":None}
        )
    )
    def post(self, request, format=None):
        user_id = request.data.get('user_id')
        start_date = request.data.get('start_date')
        end_date = request.data.get('end_date')
        
        now = timezone.now()
        transfer_tickets = TransferTicket.objects.filter(
            nft_ticket__user = user_id
        )
        
        # 기간 입력된 경우 추가 필터링
        if start_date:
            transfer_tickets = transfer_tickets.filter(nft_ticket__performance_session__session_datetime__gte=parse_date(start_date))
        if end_date:
            transfer_tickets = transfer_tickets.filter(nft_ticket__performance_session__session_datetime__lte=parse_date(end_date))
        
        serializer = MyRegisteredTransferTicketSerializer(transfer_tickets, many=True)
        return Response(serializer.data)
    
class MyTransferableTicketView(views.APIView):
    """
    양도 가능한 내 티켓 리스트 조회 (기간 필터)
    """
    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "user_id": openapi.Schema(type=openapi.TYPE_INTEGER),
                "start_date": openapi.Schema(type=openapi.TYPE_STRING),
                "end_date": openapi.Schema(type=openapi.TYPE_STRING),
            },
            required=["user_id"],
            example={"user_id":1, "start_date":"2025-07-20", "end_date":None}
        )
    )
    def post(self, request, format=None):
        user_id = request.data.get('user_id')
        start_date = request.data.get('start_date')
        end_date = request.data.get('end_date')
        
        now = timezone.now()
        tickets = Ticket.objects.filter(
            user = user_id,
            transferticket__isnull=True,
            performance_session__session_datetime__gte = now
        )
        
        # 기간 입력된 경우 추가 필터링
        if start_date:
            tickets = tickets.filter(performance_session__session_datetime__gte=parse_date(start_date))
        if end_date:
            tickets = tickets.filter(performance_session__session_datetime__lte=parse_date(end_date))
        
        serializer = MyTransferableTicketSerializer(tickets, many=True)

        return Response(serializer.data)

class TransferTicketRegisterView(views.APIView):
    """
    양도 등록 요청
    """
    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "ticket_id": openapi.Schema(type=openapi.TYPE_STRING),
                "is_public_transfer": openapi.Schema(type=openapi.TYPE_BOOLEAN),
                "transfer_ticket_price": openapi.Schema(type=openapi.TYPE_INTEGER),
            },
            required=["ticket_id", "is_public_transfer"],
            example={
                "ticket_id": "0xa0b869-91c6-218b-36c1d-19d4aeb0c",
                "is_public_transfer": True,
                "transfer_ticket_price": None
            }
        )
    )
    def post(self, request, format=None):
        ticket_id = request.data.get('ticket_id')
        is_public_transfer = request.data.get('is_public_transfer')
        transfer_ticket_price = request.data.get('transfer_ticket_price')
        
        nft_ticket = get_object_or_404(Ticket, ticket_id=ticket_id)
        if not transfer_ticket_price: # 양도 가격 입력X면 정가로 세팅
            transfer_ticket_price = nft_ticket.seat.seat_pricing.price
        
        if TransferTicket.objects.filter(nft_ticket = ticket_id).exists(): # 양도 등록된 적이 있으면 (취소했다 재등록)
            transfer_ticket = TransferTicket.objects.get(nft_ticket = ticket_id)
            if transfer_ticket.transfer_status == 'cancelled':
                transfer_ticket.transfer_status = 'pending'
                transfer_ticket.is_public_transfer = is_public_transfer
                transfer_ticket.transfer_ticket_price = transfer_ticket_price
                transfer_ticket.save()
        else: # 양도 등록된 적 없으면
            transfer_ticket = TransferTicket.objects.create(
                nft_ticket = nft_ticket,
                is_public_transfer = is_public_transfer,
                transfer_ticket_price = transfer_ticket_price
            )
            transfer_ticket.save()
        
        # 티켓 상태도 변경
        nft_ticket.ticket_status = 'transferring'
        nft_ticket.save()
        
        serializer = TransferTicketRegisterSerializer(transfer_ticket)
        data = serializer.data
        
        # 비공개 거래면 고유번호 발급
        if not data["is_public_transfer"]:
            new_unique_code_data = generate_unique_code(data["transfer_ticket_id"])
            data["unique_code"] = new_unique_code_data.temp_unique_code
            data["unique_code_created_datetime"] = new_unique_code_data.created_datetime
        
        return Response(data, status=status.HTTP_201_CREATED)


class TransferTicketCancelView(views.APIView):
    """
    양도 취소 요청
    """
    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "transfer_ticket_id": openapi.Schema(type=openapi.TYPE_INTEGER),
            },
            required=["transfer_ticket_id"],
            example={"transfer_ticket_id":1}
        )
    )
    def post(self, request, format=None):
        transfer_ticket_id = request.data.get('transfer_ticket_id')
        transfer_ticket = get_object_or_404(TransferTicket, transfer_ticket_id=transfer_ticket_id)
        
        # 양도 진행중/완료/취소 상태면 403_FORBIDDEN 반환
        if transfer_ticket.transfer_status != 'pending':
            return Response(
                {
                    'error': 'Transfer cannot be cancelled',
                    'transfer_status': transfer_ticket.transfer_status
                },
                status=status.HTTP_403_FORBIDDEN
            )
        
        # 양도 취소 후 200_OK 반환
        transfer_ticket.transfer_status = 'cancelled'
        transfer_ticket.save()
        
        nft_ticket = transfer_ticket.nft_ticket
        nft_ticket.ticket_status = 'pending'
        nft_ticket.save()
        
        return Response(
            {
                'detail':'Transfer successfully cancelled',
                'transfer_ticket_id': transfer_ticket.transfer_ticket_id,
                'transfer_status': transfer_ticket.transfer_status
            },
            status=status.HTTP_200_OK
        )
    
class TransferTicketTogglePublicView(views.APIView):
    """
    양도 방식 변경 요청
    """
    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "transfer_ticket_id": openapi.Schema(type=openapi.TYPE_INTEGER),
            },
            required=["transfer_ticket_id"],
            example={"transfer_ticket_id":1}
        )
    )
    def post(self, request, format=None):
        transfer_ticket_id = request.data.get('transfer_ticket_id')
        transfer_ticket = get_object_or_404(TransferTicket, transfer_ticket_id=transfer_ticket_id)
        
        # 양도 진행중/완료/취소 상태면 403_FORBIDDEN 반환
        if transfer_ticket.transfer_status != 'pending':
            return Response(
                {
                    'error': 'Transfer method (public/private) cannot be changed',
                    'transfer_status': transfer_ticket.transfer_status
                },
                status=status.HTTP_403_FORBIDDEN
            )
        
        # 양도 방식 변경
        transfer_ticket.is_public_transfer = not transfer_ticket.is_public_transfer
        transfer_ticket.save()
        
        serializer = TransferTicketRegisterSerializer(transfer_ticket)
        data = serializer.data
        
        # 공개 -> 비공개면 고유번호 발급
        if not data["is_public_transfer"]:
            new_unique_code_data = generate_unique_code(data["transfer_ticket_id"])
            data["unique_code"] = new_unique_code_data.temp_unique_code
            data["unique_code_created_datetime"] = new_unique_code_data.created_datetime
        
        # 비공개 -> 공개면 고유번호 비활성화
        old_unique_code_data = TransferTicketUniqueCode.objects.filter(
            transfer_ticket=transfer_ticket_id
        ).order_by('-created_datetime').first() # 가장 마지막에 생성된 데이터
        if old_unique_code_data:
            old_unique_code_data.is_replaced_by_new_code = True
            old_unique_code_data.save()
        
        return Response(data, status=status.HTTP_200_OK)

class TransferTicketProcessView(views.APIView):
    """
    양도 이행 요청 API
    """
    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "transfer_ticket_id": openapi.Schema(type=openapi.TYPE_INTEGER),
                "buyer_user_id": openapi.Schema(type=openapi.TYPE_INTEGER),
            },
            required=["transfer_ticket_id", "buyer_user_id"],
            example={"transfer_ticket_id":1, "buyer_user_id":1}
        )
    )
    def post(self, request, format=None):
        transfer_ticket_id = request.data.get('transfer_ticket_id')
        buyer_user_id = request.data.get('buyer_user_id')
        
        transfer_ticket = get_object_or_404(TransferTicket, transfer_ticket_id=transfer_ticket_id)
        old_nft_ticket = transfer_ticket.nft_ticket
        seller = old_nft_ticket.user
        buyer = get_object_or_404(User, user_id=buyer_user_id)
        session = old_nft_ticket.performance_session
    
        # 데이터는 있으나 양도 불가능한 경우 403_FORBIDDEN 반환
        if transfer_ticket.transfer_status != "pending":
            return Response({"error": f"양도 상태 - {transfer_ticket.transfer_status}"}, status=status.HTTP_403_FORBIDDEN)
        if seller == buyer:
            return Response({"error": "구매자(양수자)는 판매자(양도자)와 달라야 함"}, status=status.HTTP_403_FORBIDDEN)
        if Ticket.objects.filter(user=buyer, performance_session=session).exists():
            return Response({"error": "1인 1티켓만 가능"}, status=status.HTTP_403_FORBIDDEN)
        
        # NFT 양도 시도 (트랜잭션 해시 받음)
        try:
            token_id = old_nft_ticket.nft_token_id
            from_did = seller.did
            to_did = buyer.did
            to_address = os.getenv("TO_ADDRESS")
            tx_hash = transfer_ticket_process(token_id, from_did, to_did, to_address)
            # print(f"블록체인 함수 완료 - tx_hash: {tx_hash}")
            
            # DB 업데이트: 기존 티켓 비활성화
            old_nft_ticket.is_disabled = True
            old_nft_ticket.save()
            # print("DB 업데이트: 기존 티켓 비활성화")
            
            # DB 업데이트: 새 티켓 추가
            new_nft_ticket = Ticket.objects.create(
                user=buyer,
                performance_session=old_nft_ticket.performance_session,
                seat=old_nft_ticket.seat,
                # payment=새 데이터,
                transaction_hash=tx_hash,
                nft_token_id=token_id,
                nft_status='minted'
            )
            new_nft_ticket.save()
            # print("DB 업데이트: 새 티켓 추가")
            
            # DB 업데이트: 양도 완료
            transfer_ticket.transfer_status = 'completed'
            transfer_ticket.finished_datetime = timezone.now()
            transfer_ticket.save()
            # print("DB 업데이트: 양도 완료")
        except Exception as e:
            print(f"NFT 양도 실패: {e}")
            return Response({"error": "NFT 양도 실패"}, status=status.HTTP_400_BAD_REQUEST)
        
        serializer = TransferTicketProcessSerializer(transfer_ticket)
        data = serializer.data
        return Response(data, status=status.HTTP_200_OK)

class IdentityVerificationRecordView(views.APIView):
    """
    추가VC인증 정보 저장
    """
    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "user_id": openapi.Schema(type=openapi.TYPE_INTEGER),
                "verification_method": openapi.Schema(type=openapi.TYPE_STRING),
                "is_success": openapi.Schema(type=openapi.TYPE_BOOLEAN),
                "verification_result": openapi.Schema(type=openapi.TYPE_OBJECT, #TODO: serializer 이용해서 가독성 좋게 수정할 것
                    properties={
                        "did": openapi.Schema(type=openapi.TYPE_STRING),
                        "pid": openapi.Schema(type=openapi.TYPE_STRING),
                        "name": openapi.Schema(type=openapi.TYPE_STRING),
                        "phone": openapi.Schema(type=openapi.TYPE_STRING),
                        "birthday": openapi.Schema(type=openapi.TYPE_STRING),
                        "sex": openapi.Schema(type=openapi.TYPE_STRING),
                        "provider": openapi.Schema(type=openapi.TYPE_STRING),
                        "address": openapi.Schema(type=openapi.TYPE_STRING),
                        "copy_id": openapi.Schema(type=openapi.TYPE_STRING),
                        "biometric_hash": openapi.Schema(type=openapi.TYPE_STRING),
                    }                            
                )
            },
            required=["user_id", "verification_method", "is_success"],
            example={
                "user_id":1,
                "verification_method": "comrc",
                "is_success": True,
                "verification_result": {    "did": "did:kr:mobileid:3Q…",
                                            "pid": "cokakao",
                                            "name": "홍길동",
                                            "phone": "010-0000-0000", 
                                            "birthday": "20021215",
                                            "sex": "M",
                                            "provider": "comrc",
                                            "address": "서울특별시 ㅇㅇ구 ㅇㅇ로 12",
                                            "copy_id": "TODO: 예시 추후 수정",
                                            "biometric_hash": "TODO: 예시 추후 수정"
                                        }
            }
        )
    )
    def post(self, request, format=None):
        user_id = request.data.get('user_id')
        method = request.data.get('verification_method') # verification_result['pid']
        is_success = request.data.get('is_success')
        verification_result = request.data.get('verification_result')
        
        user = get_object_or_404(User, user_id=user_id)
        
        level = 'mobile_id_totally' if is_success else ''
        
        # 인증 시도 기록
        attemp_record = UserVerificationAttempt.objects.create(
            user_id = int(user_id),
            verification_method = method,
            prev_verification_level = user.verification_level,
            new_verification_level = level if is_success else user.verification_level,
            is_successful = True
        )
        attemp_record.save()
        
        # (성공 시에만) 수집한 개인정보 DB에 저장 (XXX: 암호화 필요)
        if is_success:
            # 인증 상태, 시각 업데이트
            user.verification_level = level
            user.last_verification_datetime = timezone.now()
            # 필수 수집 정보
            user.did = verification_result['did']
            user.full_name = verification_result['name']
            user.phone_number = verification_result['phone']
            user.birth_date = datetime.strptime(verification_result['birthday'], '%Y%m%d').date()
            user.sex = verification_result['sex']
            user.save()
        
            # 추가VC인증 기록
            if TransferTracking.objects.filter(user__user_id=user_id).exists():
                transfer_tracking = get_object_or_404(TransferTracking, user__user_id=user_id)
                transfer_tracking.address = verification_result['address']
                transfer_tracking.updated_at = timezone.now()
                transfer_tracking.save()
            else:
                transfer_tracking = TransferTracking.objects.create(
                    user = user,
                    address = verification_result['address']
                )
                attemp_record.save()
        
        return Response(
            {
                'message': '추가VC인증 결과 저장 완료',
                'user_id': user.user_id,
                'is_success': is_success,
                'verification_method': method,
                'verification_level': level if is_success else user.verification_level,
            },
            status=status.HTTP_201_CREATED
        )