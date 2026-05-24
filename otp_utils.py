import os
import random
import string
import time
from typing import Optional

# Keep TTL here for OTP generation guidance; canonical storage is in the DB.
OTP_TTL_SECONDS = int(os.getenv('OTP_TTL', '300'))


def generate_otp(length: int = 6) -> str:
    """Create a numeric OTP string."""
    return ''.join(random.choices(string.digits, k=length))


def request_otp(user_identifier: str) -> str:
    """Return a fresh OTP for the caller to persist in the DB.

    NOTE: This function no longer keeps an in-memory copy. Callers should
    store the OTP using `create_otp(user_id, otp, expires_at)` in the DB.
    """
    return generate_otp()


def verify_otp(user_id: int, otp: str) -> bool:
    """Verify OTP against the database record (helper wrapper).

    This is a convenience function that reads the DB record and enforces
    expiry + one-time use semantics. Returns True when verified and
    removes the DB record.
    """
    try:
        from database import get_otp, delete_otp
    except Exception:
        return False

    record = get_otp(user_id)
    if not record:
        return False
    if int(time.time()) > record['expires_at']:
        try:
            delete_otp(user_id)
        except Exception:
            pass
        return False
    if record['otp'] != otp:
        return False
    try:
        delete_otp(user_id)
    except Exception:
        pass
    return True
