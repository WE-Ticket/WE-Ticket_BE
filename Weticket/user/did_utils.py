# did_utils.py
import base58
import base64
import json
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.utils import Prehashed, encode_dss_signature

def verify_did_proof(did_doc: dict) -> bool:
    """DID Document의 proof(서명) 필드를 검증합니다."""
    proof = did_doc.get("proof", {})
    # 클라이언트 구현에 따라 proofValue 또는 proof_value 사용 가능
    proof_value_multibase = proof.get("proofValue") or proof.get("proof_value")
    verification_method_ref = proof.get("verificationMethod") or proof.get("verification_method")

    if not proof_value_multibase or not verification_method_ref:
        print("[FAIL] 서명 검증 실패: proof 필드 또는 하위 필드 누락")
        return False
    
    try:
        proof_value_b58 = proof_value_multibase
        if proof_value_multibase.startswith('z'):
            proof_value_b58 = proof_value_multibase[1:]
        print("[DEBUG] 멀티베이스 접두사 'z'를 제거했습니다.")
        raw_signature_from_client = base58.b58decode(proof_value_b58)
    except Exception as e:
        print(f"[FAIL] 서명 검증 실패: proofValue 디코딩 오류 - {e}")
        return False
    
    # [수정] 서명 길이 처리 로직
    raw_signature = raw_signature_from_client
    print(f"[DEBUG] 수신된 서명 길이: {len(raw_signature_from_client)}")
    
    # 수신된 서명이 64바이트(r+s+v)넘으면, 맨 뒤 (v)를 제거하고 앞 64바이트만 사용
    if len(raw_signature_from_client) == 65:
        raw_signature = raw_signature_from_client[:64]
        print("[DEBUG] 65바이트 서명(r+s+v) 감지. 뒤 1바이트 제거 후 64바이트로 처리.")
        r_bytes = raw_signature[:32]
        s_bytes = raw_signature[32:]
        print("r (hex):", r_bytes.hex())
        print("s (hex):", s_bytes.hex())
    
    
    # --- [추가] Raw 서명을 DER 형식으로 변환하는 로직 ---
    try:
        if len(raw_signature) != 64:
            print(f"[FAIL] 서명 검증 실패: Raw 서명의 길이가 64바이트가 아닙니다 (길이: {len(raw_signature)})")
            return False
        
        # 64바이트를 32바이트씩 잘라 r과 s 정수 값으로 변환
        r = int.from_bytes(raw_signature[:32], 'big')
        s = int.from_bytes(raw_signature[32:], 'big')

        # cryptography 라이브러리가 기대하는 ASN.1 DER 형식으로 변환
        signature = encode_dss_signature(r, s)
    except Exception as e:
        print(f"[FAIL] 서명 검증 실패: Raw 서명을 DER로 변환 중 오류 - {e}")
        return False

    vm_list = did_doc.get("verificationMethod", [])
    vm_to_verify = None
    vm_id_fragment = verification_method_ref.split("#")[-1]

    for vm in vm_list:
        if vm.get("id") == vm_id_fragment:
            vm_to_verify = vm
            break
    
    if not vm_to_verify:
        print(f"[FAIL] 서명 검증 실패: verificationMethod '{vm_id_fragment}'를 찾을 수 없음")
        return False

    pubkey_multibase = vm_to_verify.get("publicKeyMultibase")
    if not pubkey_multibase:
        print("[FAIL] 서명 검증 실패: publicKeyMultibase 누락")
        return False

    try:
        # Multibase 'z' 접두사 제거 후 Base58 디코딩
        pubkey_bytes = base58.b58decode(pubkey_multibase[1:])
    except Exception as e:
        print(f"[FAIL] 서명 검증 실패: 공개키 Base58 디코딩 오류 - {e}")
        return False

    try:
        public_key = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), pubkey_bytes)
    except Exception as e:
        print(f"[FAIL] 서명 검증 실패: EC 공개키 로딩 오류 - {e}")
        return False
    
    # --- [수정] 서명 대상이 된 원본 데이터를 재구성하는 방식 변경 ---
    doc_to_verify = json.loads(json.dumps(did_doc))  # deepcopy
    if "proof" in doc_to_verify and "proofValue" in doc_to_verify["proof"]:
        del doc_to_verify["proof"]["proofValue"]

    message = json.dumps(doc_to_verify, separators=(',', ':'), sort_keys=True).encode("utf-8")
     # 디버깅을 위해 추가
    print("--- SERVER SIDE ---")
    print("Verifying JSON String:", message.decode('utf-8'))
    # 디버깅 끝
    digest = hashes.Hash(hashes.SHA256())
    digest.update(message)
    hashed_message = digest.finalize()

    # 디버그: digest 값 비교
    print("서버 digest:", hashed_message.hex())

    try:
        # ECDSA 서명은 해시된 메시지를 검증
        public_key.verify(signature, hashed_message, ec.ECDSA(Prehashed(hashes.SHA256())))
        print("[SUCCESS] 서명 검증 성공!")
        return True
    except InvalidSignature:
        print("[FAIL] 서명 검증 실패: 서명이 일치하지 않음 (Invalid Signature)")
        return False
    except Exception as e:
        print(f"[FAIL] 서명 검증 중 알 수 없는 오류: {e}")
        return False
