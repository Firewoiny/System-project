import os
import logging
from typing import Optional

try:
    import requests
except ImportError:
    requests = None


def _telegram_bot_token() -> str:
    """Read token at call time so .env is respected after load_dotenv()."""
    return (os.getenv('TELEGRAM_BOT_TOKEN') or '').strip()


def _is_placeholder_signup_contact(contact: str) -> bool:
    """Signup uses @{username}_telegram — not a valid Telegram chat target."""
    c = (contact or '').strip().lower()
    return bool(c) and c.endswith('_telegram')


def _effective_telegram_chat_id(linked_chat_id: Optional[str], contact: str) -> Optional[str]:
    """Pick a chat_id for sendMessage: linked account, then env fallback, else real @user if not placeholder."""
    if linked_chat_id:
        return str(linked_chat_id).strip()
    env_id = (os.getenv('TELEGRAM_CHAT_ID') or '').strip()
    if env_id:
        return env_id
    c = (contact or '').strip()
    if c and not _is_placeholder_signup_contact(c):
        return c
    return None


def send_otp_to_telegram(
    contact: str,
    otp: str,
    chat_id: Optional[str] = None,
    message_body: Optional[str] = None,
) -> dict[str, str]:
    """Send or simulate sending an OTP via Telegram.

    If TELEGRAM_BOT_TOKEN is set, this function will attempt to call the Telegram Bot API.
    Uses linked chat_id, then TELEGRAM_CHAT_ID from env, then a non-placeholder contact.
    Signup placeholders like @user_telegram are never used as API chat_id.
    """
    message = message_body if message_body else f'Your Telebirr OTP is: {otp}'

    effective = _effective_telegram_chat_id(chat_id, contact)

    token = _telegram_bot_token()
    if token and requests:
        if not effective:
            return {
                'status': 'simulated',
                'message': (
                    'No Telegram chat target: link your account at /telegram or set TELEGRAM_CHAT_ID in .env '
                    '(numeric id from @userinfobot). OTP is not returned to the browser unless EXPOSE_OTP_IN_RESPONSE=1.'
                ),
                'otp': otp,
            }
        try:
            api_url = f'https://api.telegram.org/bot{token}/sendMessage'
            payload = {'chat_id': effective, 'text': message}
            response = requests.post(api_url, json=payload, timeout=10)
            response.raise_for_status()
            return {'status': 'sent', 'message': 'OTP sent via Telegram', 'telegram_response': response.json()}
        except Exception as exc:
            logging.warning('Telegram send failed: %s', exc)
            return {'status': 'error', 'message': str(exc)}

    if effective:
        return {
            'status': 'simulated',
            'message': f'OTP would be sent to Telegram chat_id {effective}',
            'otp': otp,
        }
    return {
        'status': 'simulated',
        'message': f'OTP would be sent to placeholder contact {contact!r} (not a real Telegram user)',
        'otp': otp,
    }
