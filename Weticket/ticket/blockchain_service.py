import os
from web3 import Web3
import json
from dataclasses import dataclass
from dotenv import load_dotenv
import threading
import requests
load_dotenv()
# 환경 변수에서 값 가져오기
CHAIN_URL = os.getenv("CHAIN_URL")
PRIVATE_KEY = os.getenv("PRIVATE_KEY")
NFT_CONTRACT_ADDRESS = os.getenv("NFT_CONTRACT_ADDRESS")

# web3 인스턴스 생성
w3 = Web3(Web3.HTTPProvider(CHAIN_URL))

# 지갑 주소 (개인키로부터)
account = w3.eth.account.from_key(PRIVATE_KEY)

# 컨트랙트 로드 (JSON 파일 경로에 맞게 변경)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
# abi_path = os.path.abspath(os.path.join(BASE_DIR, "../../../WE-Ticket_BlockChain/contracts/WETicketNFT.sol"))
abi_path = os.path.abspath(os.path.join(BASE_DIR, "./WETicketNFT.json"))


with open(abi_path, "r") as abi_file:
    contract_data = json.load(abi_file)
    contract_abi = contract_data["abi"]

# 컨트랙트 인스턴스
contract = w3.eth.contract(address=w3.to_checksum_address(NFT_CONTRACT_ADDRESS), abi=contract_abi)

@dataclass
class TicketInfo:
    concertId: int
    sessionId: int
    seatGrade: str
    seatZone: str
    seatNumber: str
    price: int
    datetime: int
    issueTimestamp: int
    isTransferable: bool
    isUsed: bool


nonce_lock = threading.Lock()
current_nonce = None


def get_next_nonce(w3, account_address):
    global current_nonce
    with nonce_lock:
        if current_nonce is None:
            current_nonce = w3.eth.get_transaction_count(account_address, "pending")
        else:
            current_nonce += 1
        return current_nonce

def mint_ticket(performance_id, session_id, seat_grade, seat_zone, seat_number, price, datetime_ts, auth_timestamp_ts):
    """
    NFT 티켓 minting 함수 (Omnione RPC 버전)
    :return: tx_hash, token_id
    """
    global current_nonce

    try:
        # 1. 트랜잭션 생성
        nonce = get_next_nonce(w3, account.address)
        txn = contract.functions.mintTicket(
            performance_id, session_id, seat_grade, seat_zone, seat_number,
            price, datetime_ts, auth_timestamp_ts
        ).build_transaction({
            'from': account.address,
            'nonce': nonce,
            'gas': 500000,
            'gasPrice': 0,
            'value': 0
        })

        # 2. 트랜잭션 서명
        signed_txn = w3.eth.account.sign_transaction(txn, private_key=PRIVATE_KEY)
        signed_tx_hex = signed_txn.raw_transaction.hex()

        # 3. Omnione RPC로 전송
        payload = {
            "jsonrpc": "2.0",
            "method": "eth_sendRawTransaction",
            "params": [signed_tx_hex],
            "id": 1
        }

        response = requests.post(CHAIN_URL, json=payload)
        result = response.json()

        if "error" in result:
            raise Exception(f"Transaction failed: {result['error']}")

        tx_hash = result.get("result")
        print(f"Transaction sent, tx_hash: {tx_hash}")

        # 4. 영수증 확인 (옵션: Besu RPC에서 확인)
        receipt = w3.eth.wait_for_transaction_receipt(tx_hash)
        if receipt.status != 1:
            raise Exception("Transaction failed")

        # 5. 이벤트 로그 디코딩
        logs = contract.events.TicketMinted().process_receipt(receipt)
        if not logs:
            raise Exception("TicketMinted 이벤트 로그가 없습니다")

        token_id = logs[0]['args']['tokenId']
        print(f"디코딩된 tokenId: {token_id}")

        return tx_hash, token_id

    except Exception as e:
        import traceback
        error_message = traceback.format_exc()
        print("=== mint_ticket ERROR ===")
        print(error_message)
        # nonce 초기화
        with nonce_lock:
            current_nonce = None
        raise Exception("Transaction failed")


def get_token_uri(token_id: int):
    """
    NFT 토큰 URI 조회 함수
    :param token_id: 토큰 ID
    :return: tokenURI (str)
    """
    try:
        uri = contract.functions.tokenURI(token_id).call()
        return uri
    except Exception as e:
        raise e

def get_token_uri(token_id):
    """
    NFT 토큰 소유자의 DID를 불러오는 함수
    """
    try:
        did = contract.functions.getDID(token_id).call()
        print(f"토큰 {token_id}의 현재 소유자 DID: {did}")
        return did
    except Exception as e:
        print(f"토큰 {token_id}의 DID 조회 실패: {e}")
        raise e

def get_ticket_info_by_token_id(token_id):
    """
    NFT 토큰 id로 티켓 정보를 불러오는 함수
    """
    try:
        ticket_info_by_list = contract.functions.tickets(token_id).call() # list로 반환
        ticket_info = TicketInfo(*ticket_info_by_list) # class로 형변환
        print(f"토큰 {token_id}의 티켓 정보: {ticket_info}")
        return ticket_info
    except Exception as e:
        print(f"토큰 {token_id}의 티켓 정보 조회 실패: {e}")
        raise e