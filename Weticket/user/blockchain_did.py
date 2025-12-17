# blockchain_did.py
import requests
from web3 import Web3, Account
import json
import os
from dotenv import load_dotenv
from web3.exceptions import ContractLogicError, BadFunctionCallOutput, ABIFunctionNotFound

load_dotenv()


CHAIN_URL = os.getenv("CHAIN_URL")
PRIVATE_KEY = os.getenv("PRIVATE_KEY")
CONTRACT_ADDRESS = Web3.to_checksum_address(os.getenv("DID_CONTRACT_ADDRESS"))
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

with open(os.path.join(BASE_DIR, "open_did_abi.json"), "r") as f:
    contract_abi = json.load(f)

# web3 인스턴스 생성
w3 = Web3(Web3.HTTPProvider(CHAIN_URL))

# 지갑 주소 (개인키로부터)
account = w3.eth.account.from_key(PRIVATE_KEY)

contract = w3.eth.contract(address=CONTRACT_ADDRESS, abi=contract_abi)

# 트랜잭션 서명에 사용할 서버(관리자)의 개인키
SERVER_PRIVATE_KEY = os.getenv("SERVER_PRIVATE_KEY")
if not SERVER_PRIVATE_KEY:
    raise ValueError("환경변수 'SERVER_PRIVATE_KEY'가 설정되어 있지 않습니다.")

SERVER_ACCOUNT_ADDRESS = Account.from_key(SERVER_PRIVATE_KEY).address

# [수정] 스마트 컨트랙트의 VerificationMethod type enum에 맞게 매핑
# 예시: Solidity에서 enum VmType { Secp256r1, ... } 이렇게 선언했다면, 순서대로 0, 1, ...
# WE-Ticket_DID/contracts/data/VerificationMethodLibrary.sol 에 정의된 대로 enum 수정
VM_TYPE_MAP = {
    # "Secp256r1VerificationKey2018": 0,
    "RsaVerificationKey2018": 0,
    "Secp256k1VerificationKey2018": 1,
    "Secp256r1VerificationKey2018": 2,
}

def normalize_auth_type(v):
    """
    입력이 문자열("BIO")이든, 표시용 숫자(1/2/4)이든, 혹은 이미 0/1/2이든 최종적으로 enum 인덱스(0/1/2)로 안전 변환.
    클라이언트 did doc 기준 비트 마스크로 반환 중 (1/2/4)
    """
    if isinstance(v, str):
        m = {"Free": 0, "PIN": 1, "BIO": 2}
        if v not in m:
            raise ValueError(f"지원하지 않는 authType 문자열: {v}")
        return m[v]
    if isinstance(v, int):
        # 스마트 컨트랙트 상 정의된 비트마스크(1/2/4) → enum(0/1/2)
        mm = {1:0, 2:1, 4:2, 0:0, 
              3: None, 5: None, 6: None, 7: None}
        if v in mm:
            if mm[v] is None:
                raise ValueError(f"authType 복수 선택({v})은 지원하지 않습니다.")
            return mm[v]
        if v in (0,1,2):
            return v
        raise ValueError(f"authType 숫자 범위/형식 오류: {v}")
    raise ValueError(f"authType 타입 오류: {type(v).__name__}")

def register_did_to_besu(did_doc: dict):
    print("[REG] RPC:", getattr(w3.provider, 'endpoint_uri', 'n/a'))
    print("[REG] Chain ID:", w3.eth.chain_id)
    print("[REG] Using address:", contract.address)
    try:
        # --- 1. 스마트 컨트랙트의 구조체 형식에 맞게 Python 튜플 생성 ---
        
        # `verificationMethod` 배열을 튜플 배열로 변환
        vm_list_for_contract = []
        for vm in did_doc.get("verificationMethod", []):
            vm_type_as_int = VM_TYPE_MAP.get(vm.get("type")) #기본은 "Secp256r1VerificationKey2018": 2
            auth_type_as_int = normalize_auth_type(vm.get("authType")) #기본은 BIO : 2
            vm_tuple = (
                vm.get("id", ""),
                vm_type_as_int, # type (uint8)
                vm.get("controller", ""),
                vm.get("publicKeyMultibase", ""),
                auth_type_as_int 
            )
            vm_list_for_contract.append(vm_tuple)
        
        print(f"[DEBUG] vm list for contract : {vm_list_for_contract}")

        # DID Document 전체를 하나의 튜플로 구성
        # [주의!] 이 순서는 스마트 컨트랙트의 struct 멤버 순서와 정확히 일치해야 합니다.
        # 에러 로그의 시그니처를 기반으로 순서를 맞춥니다.

        # null이라도 추가하기
        services_for_contract = []
        for svc in did_doc.get("services", []):
            services_for_contract.append((
                svc.get("id", ""),
                svc.get("serviceType", svc.get("type", "")),
                svc.get("serviceEndpoint", []),  
            ))

        did_doc_tuple = (
            did_doc.get("@context", []),              # string[]
            did_doc.get("id", ""),                     # string
            did_doc.get("controller", ""),             # string
            did_doc.get("created", ""),                # string
            did_doc.get("updated", ""),                # string
            did_doc.get("versionId", ""),             # string
            did_doc.get("deactivated", False),         # bool
            vm_list_for_contract,                      # VerificationMethod[]
            did_doc.get("assertionMethod", []),        # string[]
            did_doc.get("authentication", []),         # string[]
            [], # keyAgreement                          # string[]
            [], # capabilityInvocation                # string[]
            [], # capabilityDelegation                 # string[]
            services_for_contract,                      # ServiceLibrary.Service[] services;
        )

        print(f"[DEBUG] did doc tuple : {did_doc_tuple}")
        
        # 디버깅용 사전 revert 여부 확인
        fn = contract.functions.registDidDoc(did_doc_tuple)
        try:
            gas_est = fn.estimate_gas({'from': SERVER_ACCOUNT_ADDRESS})
            print("[estimateGas]", gas_est)
        except ValueError as e:
            print("[estimateGas revert]", e.args[0] if e.args else e); return False, None
        try:
            fn.call({'from': SERVER_ACCOUNT_ADDRESS})
        except ValueError as e:
            print("[eth_call revert]", e.args[0] if e.args else e); return False, None
        
        gas_limit = int(gas_est * 1.2)
        
        # --- 2. 튜플을 인자로 하여 트랜잭션 생성 ---
        
        nonce = w3.eth.get_transaction_count(SERVER_ACCOUNT_ADDRESS)
        # nonce = get_next_nonce(w3, account.address)
    
        # txn = contract.functions.registDidDoc(did_doc_tuple).build_transaction({
        #     'from': SERVER_ACCOUNT_ADDRESS,
        #     'nonce': nonce,
        #     'gas': gas_limit,
        #     'maxFeePerGas': w3.to_wei('20', 'gwei'),
        #     'maxPriorityFeePerGas': w3.to_wei('1', 'gwei'),
        #     'chainId': w3.eth.chain_id,
        # })

        txn = contract.functions.registDidDoc(did_doc_tuple).build_transaction({
            'from': SERVER_ACCOUNT_ADDRESS,
            'nonce': nonce,
            'gas': gas_limit,
            'gasPrice': 0, 
            "value" : 0
        })

        signed_txn = w3.eth.account.sign_transaction(txn, private_key=SERVER_PRIVATE_KEY)
        # tx_hash = signed_txn.raw_transaction.hex()
        # tx_hash = w3.eth.send_raw_transaction(signed_txn.raw_transaction)

        ###############33 did doc 디버깅################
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

        receipt = w3.eth.wait_for_transaction_receipt(tx_hash)

        # receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=120)
        print("[REG] mined on chain:", w3.eth.chain_id, "block:", receipt.blockNumber)
        print(f"[estimateGas] {gas_est}, using gas limit: {gas_limit}")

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

# 블록체인 디버그용 함수
def debug_contract_env(w3, contract):
    print("=== DEBUG CONTRACT ENV ===")
    try:
        print("RPC:", getattr(w3.provider, 'endpoint_uri', 'n/a'))
        print("Chain ID:", w3.eth.chain_id)
        print("eth_syncing:", w3.eth.syncing)
        print("Latest block:", w3.eth.block_number)
    except Exception as e:
        print("RPC check error:", e)

    try:
        code = w3.eth.get_code(contract.address)
        print("Contract address:", contract.address)
        print("Bytecode length:", 0 if code in (None, b"") else len(code))
        if code in (None, b""):
            print(">>> 배포 안 됨 혹은 다른 네트워크에 연결됨")
    except Exception as e:
        print("get_code error:", e)

    try:
        funcs = [
            f"{f['name']}({','.join(i['type'] for i in f.get('inputs',[]))})"
            for f in contract.abi if f.get('type')=='function'
        ]
        print("ABI functions:", funcs)
        print("getDidDoc exists? ",
              any(f.get('type')=='function' and f.get('name')=='getDidDoc' for f in contract.abi))
    except Exception as e:
        print("ABI inspect error:", e)

def get_did_doc_from_besu(did: str):
    try:
        call_opts = {'from': SERVER_ACCOUNT_ADDRESS} 
        result = contract.functions.getDidDoc(did).call(call_opts, block_identifier='latest')
        print("[DEBUG] get did doc raw result:", repr(result))

        if isinstance(result, (list, tuple)) and len(result) > 0:
            return True, result[0]
        if isinstance(result, str):
            return True, result

        print("[Blockchain] 예상치 못한 타입:", type(result))
        return False, None

    except ABIFunctionNotFound as e:
        print("[ABI] getDidDoc이 ABI에 없습니다:", e)
        debug_contract_env(w3, contract)
        return False, None
    except BadFunctionCallOutput as e:
        print("[BadFunctionCallOutput] 주소/네트워크/코드 불일치 가능성 큼:", e)
        debug_contract_env(w3, contract)
        return False, None
    except ContractLogicError as e:
        print("[Revert] ContractLogicError:", e)
        return False, None
    except ValueError as e:
        print("[RPC ValueError]", e.args[0] if e.args else e)
        debug_contract_env(w3, contract)
        return False, None
    except Exception as e:
        print("[기타 예외]", e)
        debug_contract_env(w3, contract)
        return False, None