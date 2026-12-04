import base64
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM


def get_key():
    return base64.b64decode(os.environ["FIELD_ENCRYPTION_KEY"])


def encrypt_text(plain_text):
    nonce = os.urandom(12)
    cipher = AESGCM(get_key()).encrypt(nonce, plain_text.encode(), None)
    return base64.b64encode(nonce + cipher).decode()


def decrypt_text(stored_text):
    data = base64.b64decode(stored_text)
    nonce = data[:12]
    cipher = data[12:]
    return AESGCM(get_key()).decrypt(nonce, cipher, None).decode()