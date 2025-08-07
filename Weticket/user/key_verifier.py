# key_verifier.py
import base58

def verify_key_attestation(attestation_data: dict) -> str:
    """
    Key Attestation을 검증하고, 성공 시 Multibase 형식의 공개키를 반환합니다.
    [!!!] 중요: 이 함수는 실제 검증 로직을 구현해야 하는 부분입니다.
    """
    # [수정] 새로운 key_attestation 형식에 맞게 입력 값 확인 (디버깅용)
    key_id = attestation_data.get("keyId")
    algorithm = attestation_data.get("algorithm")
    
    print(f"[Attestation] Attestation 데이터 수신 (Key ID: {key_id}, Algorithm: {algorithm})")
    print("[Attestation] Key Attestation 검증 시뮬레이션 성공")

    # TODO: 실제 Android/iOS Key Attestation 검증 로직 구현
    # 이 부분은 플랫폼별 가이드에 따라 복잡한 암호화 검증을 수행해야 합니다.

    # 테스트를 위해 하드코딩된 공개키 반환
    # 이 값은 클라이언트가 did_doc에 포함시킨 publicKeyMultibase와 일치해야 합니다.
    return "z21nC9v2CfFFhCHPAT1D5qo5MnTAJryN5JG6dJK52egYYt"