# user/services/key_manager.py

import base64
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.backends import default_backend

class KeyManager:
    def __init__(self):
        self.keys = {}

    def generate_key(self, key_id: str):
        private_key = ec.generate_private_key(ec.SECP256R1(), default_backend())
        public_key = private_key.public_key()
        self.keys[key_id] = private_key
        return key_id, public_key

    def get_public_key_pem(self, key_id: str):
        public_key = self.keys[key_id].public_key()
        return public_key.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo
        ).decode()

    def sign(self, key_id: str, message: bytes) -> str:
        signature = self.keys[key_id].sign(message, ec.ECDSA(hashes.SHA256()))
        return base64.b64encode(signature).decode()
