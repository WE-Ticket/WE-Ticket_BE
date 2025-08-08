# did_utils.py
import base58
import base64
import json
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.utils import Prehashed, encode_dss_signature
from cryptography.hazmat.primitives import serialization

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
        # ★★★ [디버깅 추가] 공개키 바이트의 형식과 길이 확인 ★★★
        print("--- Public Key Debug ---")
        print(f"Decoded pubkey length: {len(pubkey_bytes)} bytes")
        print(f"Decoded pubkey (hex): {pubkey_bytes.hex()}")
        print("------------------------")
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
        print("--- Final Verification Inputs ---")
        print("Signature (DER format):", signature.hex())
        print("Hashed Message:", hashed_message.hex())
        
        # 공개키를 압축 형식 바이트로 변환하여 출력
        final_pubkey_bytes = public_key.public_bytes(
            encoding=serialization.Encoding.X962, # cryptography 42.0.0 이상에서는 serialization을 import 해야 합니다.
            format=serialization.PublicFormat.CompressedPoint
        )
        print("Public Key (Compressed Bytes):", final_pubkey_bytes.hex())
        print("---------------------------------")
        
        # ECDSA 서명은 해시된 메시지를 검증
        public_key.verify(signature, hashed_message, ec.ECDSA(Prehashed(hashes.SHA256())))
        print("[SUCCESS] 서명 검증 성공!")
        return True
        
    except InvalidSignature:
        # ★★★ [디버깅 추가] "High-S" 서명인지 확인하고 재시도 ★★★
        print("[INFO] 서명 검증 1차 실패. 'High-S' 가변성 문제인지 확인합니다...")
        try:
            n = ec.SECP256R1.order # 타원 곡선의 order N
            # signature는 DER 형식이므로 r, s를 다시 분리해야 합니다.
            # 하지만 이미 r, s 정수 값을 가지고 있으므로 재사용합니다.
            
            if s > n // 2:
                print("[INFO] 'High-S' 서명이 감지되었습니다. 'Low-S'로 변환하여 재시도합니다.")
                s_low = n - s
                low_s_signature = encode_dss_signature(r, s_low)
                
                public_key.verify(low_s_signature, hashed_message, ec.ECDSA(Prehashed(hashes.SHA256())))
                print("[SUCCESS] 'Low-S' 변환 후 서명 검증 성공!")
                return True
            else:
                # s값이 high-s가 아니었다면, 원래 서명이 틀린 것.
                raise InvalidSignature

        except InvalidSignature:
            print("[FAIL] 서명 검증 최종 실패: 서명이 일치하지 않음 (Invalid Signature)")
            return False
        except Exception as e:
            print(f"[FAIL] 서명 검증 중 알 수 없는 오류: {e}")
            return False
    
    except Exception as e:
        print(f"[FAIL] 서명 검증 중 알 수 없는 오류: {e}")
        return False
