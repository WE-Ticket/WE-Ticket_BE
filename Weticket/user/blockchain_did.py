# blockchain_did.py
from web3 import Web3, Account
import json
import os
from dotenv import load_dotenv
from web3.exceptions import ContractLogicError

load_dotenv()

# 로컬 Hardhat/Besu 네트워크 연결
w3 = Web3(Web3.HTTPProvider(os.getenv("BLOCKCHAIN_RPC_URL", "http://127.0.0.1:8545")))

# 배포된 컨트랙트 주소 및 ABI
CONTRACT_ADDRESS = Web3.to_checksum_address(os.getenv("DID_CONTRACT_ADDRESS"))
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

with open(os.path.join(BASE_DIR, "open_did_abi.json"), "r") as f:
    contract_abi = json.load(f)

contract = w3.eth.contract(address=CONTRACT_ADDRESS, abi=contract_abi)

# 트랜잭션 서명에 사용할 서버(관리자)의 개인키
SERVER_PRIVATE_KEY = os.getenv("SERVER_PRIVATE_KEY")
if not SERVER_PRIVATE_KEY:
    raise ValueError("환경변수 'SERVER_PRIVATE_KEY'가 설정되어 있지 않습니다.")

SERVER_ACCOUNT_ADDRESS = Account.from_key(SERVER_PRIVATE_KEY).address

# [수정] 스마트 컨트랙트의 VerificationMethod type enum에 맞게 매핑
# 예시: Solidity에서 enum VmType { Secp256r1, ... } 이렇게 선언했다면, 순서대로 0, 1, ...
VM_TYPE_MAP = {
    "Secp256r1VerificationKey2018": 0,
    # 다른 타입들도 필요하면 추가
}

def register_did_to_besu(did_doc: dict):
    try:
        # --- 1. 스마트 컨트랙트의 구조체 형식에 맞게 Python 튜플 생성 ---
        
        # `verificationMethod` 배열을 튜플 배열로 변환
        vm_list_for_contract = []
        for vm in did_doc.get("verificationMethod", []):
            vm_type_as_int = VM_TYPE_MAP.get(vm.get("type"), 0) # 문자열 타입을 숫자로 변환
            vm_tuple = (
                vm.get("id", ""),
                vm_type_as_int, # type (uint8)
                vm.get("controller", ""),
                vm.get("publicKeyMultibase", ""),
                vm.get("authType", 0) # authType (uint8)
            )
            vm_list_for_contract.append(vm_tuple)

        # DID Document 전체를 하나의 튜플로 구성
        # [주의!] 이 순서는 스마트 컨트랙트의 struct 멤버 순서와 정확히 일치해야 합니다.
        # 에러 로그의 시그니처를 기반으로 순서를 맞춥니다.
        did_doc_tuple = (
            did_doc.get("@context", []),              # string[]
            did_doc.get("id", ""),                     # string
            did_doc.get("controller", ""),             # string
            did_doc.get("created", ""),                # string
            did_doc.get("updated", ""),                # string
            did_doc.get("versionId", ""),             # string
            did_doc.get("deactivated", False),         # bool
            vm_list_for_contract,                      # VerificationMethod[]
            did_doc.get("authentication", []),         # string[]
            did_doc.get("assertionMethod", []),        # string[]
            [], # keyAgreement (예시)                 # string[]
            [], # capabilityInvocation (예시)         # string[]
            [], # capabilityDelegation (예시)         # string[]
            []  # proof (서버가 등록하므로 비워둠)     # Proof[]
        )
        
        # --- 2. 튜플을 인자로 하여 트랜잭션 생성 ---
        
        nonce = w3.eth.get_transaction_count(SERVER_ACCOUNT_ADDRESS)
        
        # 더 이상 JSON 문자열이 아닌, 준비된 튜플을 전달합니다.
        txn = contract.functions.registDidDoc(did_doc_tuple).build_transaction({
            'from': SERVER_ACCOUNT_ADDRESS,
            'nonce': nonce,
            'gas': 500000,
            'gasPrice': w3.to_wei('10', 'gwei'),
        })

        signed_txn = w3.eth.account.sign_transaction(txn, private_key=SERVER_PRIVATE_KEY)
        tx_hash = w3.eth.send_raw_transaction(signed_txn.raw_transaction)

        receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=120)
        if receipt.status == 1:
            print(f"[Blockchain] 트랜잭션 성공. Block: {receipt.blockNumber}")
            initial_nonce = 0 
            return True, initial_nonce
        else:
            print(f"[Blockchain] 트랜잭션 실패. Status: {receipt.status}")
            return False, None
            
    except Exception as e:
        print(f"[Blockchain] 등록 실패: {e}")
        return False, None

def get_did_doc_from_besu(did: str):
    """did로 Besu에서 DID Document 조회"""
    try:
        # 필요 시 'from'을 명시 (권한망/permissioning 환경에서 call 거절 방지)
        call_opts = {
            # 'from': w3.eth.default_account,  # 필요하면 지정
            # 'gas': 10_000_000,               # eth_call에서 가스 추정 실패 회피용
        }

        result = contract.functions.getDidDoc(did).call(call_opts, block_identifier='latest')
        print(f"[DEBUG] raw result: {result!r}")

        if result is None:
            print("[Blockchain] getDidDoc 반환 값 None")
            return False, None

        # struct -> tuple 로 반환됨. 순서대로 언패킹
        if isinstance(result, (list, tuple)):
            if len(result) == 0:
                print("[Blockchain] getDidDoc 빈 결과")
                return False, None

            diddoc = result[0] 
            # status = result[1] if len(result) > 1 else None
            print(f"[DEBUG] DID Doc: {diddoc}")
            return True, diddoc

        # 혹시 단일 문자열만 반환한다면
        if isinstance(result, str):
            return True, result

        print(f"[Blockchain] 예상치 못한 반환 타입: {type(result)}")
        return False, None

    except ContractLogicError as e:
        # Solidity revert reason 추적
        print(f"[Blockchain] 컨트랙트 로직 리버트: {e}")
        return False, None
    except ValueError as e:
        # Besu가 반환한 RPC 에러 포맷 파싱
        msg = getattr(e, "args", [None])[0]
        print(f"[Blockchain] RPC/eth_call 오류: {msg}")
        return False, None
    except Exception as e:
        print(f"[Blockchain] 기타 예외: {e}")
        return False, None