# user/services/did_manager.py

import hashlib
import json
import datetime

class DIDManager:
    def __init__(self):
        self.documents = {}

    def gen_did(self, key_id: str):
        return f"did:example:{key_id}"

    def create_document(self, did: str, public_key_pem: str, key_id: str):
        now = datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
        doc = {
            "id": did,
            "publicKey": [{
                "id": f"{did}#{key_id}",
                "type": "EcdsaSecp256r1VerificationKey2019",
                "controller": did,
                "publicKeyPem": public_key_pem,
            }],
            "authentication": [f"{did}#{key_id}"],
            "created": now,
        }
        self.documents[did] = doc
        return doc

    def get_document(self, did: str):
        return self.documents.get(did)
