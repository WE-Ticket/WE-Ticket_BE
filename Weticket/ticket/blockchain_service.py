import os
from web3 import Web3
import json
from dataclasses import dataclass
from dotenv import load_dotenv
import threading
load_dotenv()
# 환경 변수에서 값 가져오기
SEPOLIA_URL = os.getenv("SEPOLIA_URL")
PRIVATE_KEY = os.getenv("PRIVATE_KEY")
NFT_CONTRACT_ADDRESS = os.getenv("NFT_CONTRACT_ADDRESS")

# web3 인스턴스 생성
w3 = Web3(Web3.HTTPProvider(SEPOLIA_URL))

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
    seatNumber: str
    price: int
    datetime: int
    issueTimestamp: int
    isTransferable: bool
    isUsed: bool
    currentOwnerDID: str
    authLevel: str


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


def mint_ticket(did, performance_id, session_id, seat_number, price, datetime_ts, auth_level, public_key, auth_timestamp_ts):
    """
    NFT 티켓 minting 함수
    :param to_address: NFT 받을 지갑 주소 (유저 주소)
    :param token_uri: NFT 메타데이터 URI -> 원래는 메타데이터 uri로 관리하는게 최적화된 상태긴 한데, 현재 sol 파일은 그냥 값을 입력하고 있음
    :return: 트랜잭션 해시 (str)
    """
    try:
        nonce = get_next_nonce(w3, account.address)
        txn = contract.functions.mintTicket(
            did, performance_id, session_id, seat_number,
            price, datetime_ts, auth_level,
            public_key, auth_timestamp_ts
        ).build_transaction({
            'nonce': nonce,
        })

        print("txn", txn)

        signed_txn = w3.eth.account.sign_transaction(txn, private_key=PRIVATE_KEY)
        tx_hash = w3.eth.send_raw_transaction(signed_txn.raw_transaction)

        receipt = w3.eth.wait_for_transaction_receipt(tx_hash)
        print(receipt.logs)
        if receipt.status != 1:
            raise Exception("Transaction failed")

        # 이벤트 ABI 찾기
        event_abi = None
        for item in contract_abi:
            if item.get("name") == "TicketMinted" and item.get("type") == "event":
                event_abi = item
                break

        if event_abi is None:
            raise Exception("TicketMinted 이벤트 ABI를 찾을 수 없습니다")

        # 이벤트 로그 디코딩
        logs = contract.events.TicketMinted().process_receipt(receipt)
        if not logs:
            raise Exception("TicketMinted 이벤트 로그가 없습니다")

        token_id = logs[0]['args']['tokenId']
        print(f"디코딩된 tokenId: {token_id}")

        return tx_hash.hex(), token_id

    
    except Exception as e:
        import traceback
        error_message = traceback.format_exc()
        global current_nonce
        with nonce_lock:
            current_nonce = None
        print("=== mint_ticket ERROR ===")
        raise Exception(f"Transaction failed")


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


def transfer_ticket_process(token_id, from_did, to_did, to_address):
    """
    NFT 토큰 전송 함수
    :param from_address: 보내는 사람 주소 (내 지갑)
    :param to_address: 받는 사람 주소
    :param token_id: 토큰 아이디
    :return: 트랜잭션 해시
    """
    try:
        nonce = w3.eth.get_transaction_count(account.address)
        txn = contract.functions.transferTicket( 
            token_id,      # 토큰 ID
            from_did,      # 이전 소유자 DID
            to_did,        # 새 소유자 DID  
            to_address     # 새 소유자 지갑 주소
            ).build_transaction({
            'chainId': 11155111,
            'gas': 500000,
            'gasPrice': w3.to_wei('20', 'gwei'),
            'nonce': nonce,
        })
        signed_txn = w3.eth.account.sign_transaction(txn, private_key=PRIVATE_KEY)
        tx_hash = w3.eth.send_raw_transaction(signed_txn.raw_transaction)

        receipt = w3.eth.wait_for_transaction_receipt(tx_hash)
        if receipt.status != 1:
            raise Exception("Transaction failed")

        return tx_hash.hex()
    except Exception as e:
        raise e

def get_did_by_token_id(token_id):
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