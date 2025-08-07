from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import serialization, hashes
import base64
import json

# 1) 개인키 PEM 불러오기 (파일 또는 문자열)
private_key_pem = b"""-----BEGIN EC PRIVATE KEY-----
MHcCAQEEINpEw6uEqG0p00qEAFaVs1TFtwwJyVoKKvNWv2zJPlVaoAoGCCqGSM49
AwEHoUQDQgAEoXv+LJF2JNF7UCYeMjov5J6010mIjjp1j2We2bVDpSqDdoLHoP2/
rvYmbLftyuautKyRfmBZu4iw5Q8BoMR+cQ==
-----END EC PRIVATE KEY-----
"""


private_key = serialization.load_pem_private_key(private_key_pem, password=None)

# 2) 서명 대상 payload JSON 생성 (예: id, verificationMethod, created 등)
payload = {
    "id": "did:weticket:48NtV",
    "authentication": ["weticket_key_1754486264110"],
    "verificationMethod": [
        {
            "id": "weticket_key_1754486264110",
            "type": "Secp256r1VerificationKey2018",
            "controller": "controller",
            "publicKeyMultibase": "zq6ymGzpc6TewTtCCvXRSYjD3cAh6ateF7cB4pFBF5pBw"
        }
    ],
    "created": "2025-08-06T13:17:44Z"
}

payload_bytes = json.dumps(payload, separators=(',', ':'), sort_keys=True).encode()
signature = private_key.sign(
    payload_bytes,
    ec.ECDSA(hashes.SHA256())
)
proof_value_b64 = base64.b64encode(signature).decode()
print(proof_value_b64)

print("proofValue (Base64):", proof_value_b64)
