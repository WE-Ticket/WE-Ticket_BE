# did_utils.py
import base58
import base64
import json
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.exceptions import InvalidSignature

def verify_did_proof(did_doc: dict) -> bool:
    """DID Document의 proof(서명) 필드를 검증합니다."""
    proof = did_doc.get("proof", {})
    # 클라이언트 구현에 따라 proofValue 또는 proof_value 사용 가능
    proof_value_b64 = proof.get("proofValue") or proof.get("proof_value")
    verification_method_ref = proof.get("verificationMethod") or proof.get("verification_method")

    if not proof_value_b64 or not verification_method_ref:
        print("[FAIL] 서명 검증 실패: proof 필드 또는 하위 필드 누락")
        return False

    try:
        # proofValue는 보통 Base64 URL Safe 또는 표준 Base64로 인코딩됨
        signature = base64.urlsafe_b64decode(proof_value_b64 + '==')
    except Exception as e:
        print(f"[FAIL] 서명 검증 실패: proofValue 디코딩 오류 - {e}")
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
        
    # 서명 대상이 된 원본 데이터를 재구성
    # proof 필드를 제외한 DID 문서의 복사본을 만들어 정식 직렬화
    doc_to_verify = did_doc.copy()
    del doc_to_verify["proof"]
    
    # W3C 표준에 따라 JSON-LD 정식화(Canonicalization)가 필요하지만,
    # 여기서는 간소화된 JSON 직렬화로 서명 대상을 생성
    message = json.dumps(doc_to_verify, separators=(',', ':'), sort_keys=True).encode('utf-8')
    digest = hashes.Hash(hashes.SHA256())
    digest.update(message)
    hashed_message = digest.finalize()

    try:
        # ECDSA 서명은 해시된 메시지를 검증
        public_key.verify(signature, hashed_message, ec.ECDSA(hashes.SHA256()))
        print("[SUCCESS] 서명 검증 성공!")
        return True
    except InvalidSignature:
        print("[FAIL] 서명 검증 실패: 서명이 일치하지 않음 (Invalid Signature)")
        return False
    except Exception as e:
        print(f"[FAIL] 서명 검증 중 알 수 없는 오류: {e}")
        return False