# user/services/utils.py

import hashlib
import json
from base58 import b58encode

def sha256_digest(data: bytes) -> bytes:
    return hashlib.sha256(data).digest()

def create_proof(did: str, key_id: str, version_id: str = "1", purpose="assertionMethod"):
    now = datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
    return {
        "type": "secp256r1Signature2018",
        "created": now,
        "proofPurpose": purpose,
        "verificationMethod": f"{did}?versionId={version_id}#{key_id}"
    }

def attach_signature(proof, signature: bytes):
    proof["proofValue"] = b58encode(signature).decode()
    return proof
