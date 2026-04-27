import os
import random
import string
import time
from typing import Dict

OTP_TTL_SECONDS = int(os.getenv('OTP_TTL', '300'))
_otp_store: Dict[str, dict] = {}


def generate_otp(length: int = 6) -> str:
    return ''.join(random.choices(string.digits, k=length))


def request_otp(user_id: str) -> str:
    otp = generate_otp()
    expires_at = int(time.time()) + OTP_TTL_SECONDS
    _otp_store[user_id] = {'otp': otp, 'expires_at': expires_at}
    return otp


def verify_otp(user_id: str, otp: str) -> bool:
    record = _otp_store.get(user_id)
    if not record:
        return False
    if int(time.time()) > record['expires_at']:
        _otp_store.pop(user_id, None)
        return False
    if record['otp'] != otp:
        return False
    _otp_store.pop(user_id, None)
    return True
