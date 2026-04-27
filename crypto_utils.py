import base64
import hashlib
import os
from typing import Optional
from cryptography.fernet import Fernet

HASH_ITERATIONS = 120_000
SALT_LENGTH = 16


def generate_salt() -> bytes:
    return os.urandom(SALT_LENGTH)


def hash_password(password: str, salt: Optional[bytes] = None) -> tuple[str, str]:
    if salt is None:
        salt = generate_salt()
    password_bytes = password.encode('utf-8')
    dk = hashlib.pbkdf2_hmac('sha256', password_bytes, salt, HASH_ITERATIONS, dklen=32)
    return base64.urlsafe_b64encode(dk).decode('utf-8'), base64.urlsafe_b64encode(salt).decode('utf-8')


def verify_password(stored_hash: str, stored_salt: str, password: str) -> bool:
    salt = base64.urlsafe_b64decode(stored_salt.encode('utf-8'))
    new_hash, _ = hash_password(password, salt)
    try:
        # Use compare_digest if available (Python 3.3+)
        return hashlib.compare_digest(new_hash, stored_hash)
    except AttributeError:
        # Fallback for older Python versions
        return new_hash == stored_hash


def get_fernet_key(default_key: Optional[str] = None) -> bytes:
    if default_key:
        return default_key.encode('utf-8')
    return Fernet.generate_key()


def encrypt_data(fernet_key: bytes, plaintext: str) -> str:
    f = Fernet(fernet_key)
    return f.encrypt(plaintext.encode('utf-8')).decode('utf-8')


def decrypt_data(fernet_key: bytes, token: str) -> str:
    f = Fernet(fernet_key)
    return f.decrypt(token.encode('utf-8')).decode('utf-8')
