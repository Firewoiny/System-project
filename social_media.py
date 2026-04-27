import os
import logging
from typing import Optional

try:
    import requests
except ImportError:
    requests = None


TELEGRAM_BOT_TOKEN = os.getenv('TELEGRAM_BOT_TOKEN')


def send_otp_to_telegram(contact: str, otp: str, chat_id: Optional[str] = None) -> dict[str, str]:
    """Send or simulate sending an OTP via Telegram.

    If TELEGRAM_BOT_TOKEN is set, this function will attempt to call the Telegram Bot API.
    Uses chat_id if available (for linked accounts), otherwise falls back to username.
    """
    message = f'Your Telebirr OTP is: {otp}'

    if TELEGRAM_BOT_TOKEN and requests:
        try:
            api_url = f'https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage'

            # Use chat_id if available (linked account), otherwise use @username
            if chat_id:
                payload = {'chat_id': chat_id, 'text': message}
            else:
                payload = {'chat_id': contact, 'text': message}

            response = requests.post(api_url, json=payload, timeout=10)
            response.raise_for_status()
            return {'status': 'sent', 'message': 'OTP sent via Telegram', 'telegram_response': response.json()}
        except Exception as exc:
            logging.warning('Telegram send failed: %s', exc)
            return {'status': 'error', 'message': str(exc)}

    # Simulation mode
    if chat_id:
        return {'status': 'simulated', 'message': f'OTP would be sent to linked Telegram account (chat_id: {chat_id})', 'otp': otp}
    else:
        return {'status': 'simulated', 'message': f'OTP would be sent to Telegram contact {contact}', 'otp': otp}
