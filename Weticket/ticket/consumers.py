# from channels.generic.websocket import AsyncWebsocketConsumer
from channels.generic.websocket import WebsocketConsumer
from asgiref.sync import async_to_sync

from ticket.models import Ticket
from .blockchain_service import get_did_by_token_id

import json
import base64
from django.utils import timezone

class GateConsumer(WebsocketConsumer):
    def connect(self):
        self.gate_id = self.scope['url_route']['kwargs']['gate_id']
        print(f"WebSocket 연결 시도: gate_id = {self.gate_id}")
                
        # 게이트 그룹에 추가
        self.group_name = f"gate_{self.gate_id}"
        async_to_sync(self.channel_layer.group_add)(self.group_name, self.channel_name)
        
        # 연결 수락
        self.accept()
        print("WebSocket 연결 수락됨")
        
    def disconnect(self, close_code):
        async_to_sync(self.channel_layer.group_discard)(self.group_name, self.channel_name)
        print(f"WebSocket 연결 종료: {close_code}")

    # 1. NFC 태그 시 시작 정보 송신
    def entry_start_send(self, event):
        self.send(text_data=json.dumps({
            'type': 'entry-start',
            'ticket_id': event['ticket_id'],
        }))
    
    # 2. 본인인증 정보 수신
    def receive(self, text_data):
        print(f"메시지 받음: {text_data}")
        data = json.loads(text_data)
        
        if data['type'] == 'entry-verification':
            ticket_id = data['ticket_id']
            user_auth_token = data['user_auth_token']
            
            try:
                ticket = Ticket.objects.get(ticket_id=ticket_id)
                
                # 본인인증 결과 JWT 토큰 파싱
                encoded_payment = user_auth_token.split('.')[1]
                user_auth_json = json.loads(base64.urlsafe_b64decode(encoded_payment + '=' * (4 - len(encoded_payment) % 4)))
                print("본인인증 결과: ", user_auth_json) # 테스트용이라 추후 삭제

                # 블록체인 검증 로직
                did = get_did_by_token_id(ticket.nft_token_id)
                print('블록체인did: ', did) # 테스트용이라 추후 삭제
                print('본인인증did: ', user_auth_json["userDid"]) # 테스트용이라 추후 삭제
                if did != user_auth_json["userDid"]:
                    return self.entry_result({"success": False, "message": "블록체인 상에 기록된 did와 모바일 신분증으로 인증한 did가 다릅니다."})

                # 성공 시 입장 처리
                ticket.ticket_status = 'completed'
                ticket.complete_datetime = timezone.now()
                ticket.save()
                # TODO: 블록체인 상에도 입장완료 처리

                return self.entry_result({"success": True, "message": "입장 가능합니다."})

            except Ticket.DoesNotExist:
                return self.entry_result({"success": False, "message": "존재하지 않는 티켓입니다."})
            except Exception as e:
                return self.entry_result({"success": False, "message": str(e)})

    # 3. 검증 결과 송신
    def entry_result(self, event):
        self.send(text_data=json.dumps({
            'type': 'entry-result',
            'success': event['success'],
            'message': event['message']
        }))