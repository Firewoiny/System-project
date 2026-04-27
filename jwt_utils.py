import datetime
import os
from typing import Any
import jwt

JWT_ALGORITHM = 'HS256'
JWT_EXP_DELTA_SECONDS = 900


def create_jwt_token(user_id: str, device_id: str, secret: str) -> str:
    payload = {
        'sub': user_id,
        'device_id': device_id,
        'iat': datetime.datetime.utcnow(),
        'exp': datetime.datetime.utcnow() + datetime.timedelta(seconds=JWT_EXP_DELTA_SECONDS),
    }
    return jwt.encode(payload, secret, algorithm=JWT_ALGORITHM)


def decode_jwt_token(token: str, secret: str) -> dict[str, Any]:
    return jwt.decode(token, secret, algorithms=[JWT_ALGORITHM])
