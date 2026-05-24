import hashlib
import hmac
import os
import time
import socket
from datetime import timedelta
from typing import Optional
from dotenv import load_dotenv

# Load .env before any module reads TELEGRAM_* or other settings at import time.
load_dotenv()

from flask import Flask, jsonify, request, render_template, session
from crypto_utils import (decrypt_data, encrypt_data, get_fernet_key,
                          hash_password, verify_password)
from jwt_utils import create_jwt_token, decode_jwt_token
from otp_utils import request_otp
from social_media import send_otp_to_telegram
from telebirr_simulator import simulate_telebirr_payment
from database import (
    init_db,
    create_user,
    get_user,
    create_otp,
    get_otp,
    delete_otp,
    update_device_id,
    update_password,
    record_transaction,
    list_transaction_history,
    list_transactions_for_user,
    list_users_admin,
    count_users_total,
    count_transactions_total,
    link_telegram_for_user,
)

try:
    import requests
except ImportError:
    requests = None

app = Flask(__name__, template_folder='templates', static_folder='static')
app.secret_key = os.getenv('FLASK_SECRET_KEY', os.getenv('JWT_SECRET', 'dev-session-key-change-me'))
app.permanent_session_lifetime = timedelta(hours=8)

JWT_SECRET = os.getenv('JWT_SECRET', 'default-secret-please-change')
FERNET_KEY = os.getenv('FERNET_KEY')
if not FERNET_KEY:
    raise RuntimeError(
        'FERNET_KEY must be set in environment or .env file.\n'
        'Generate one with: python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"'
    )

# Derive bytes and validate the key format by constructing a Fernet instance.
try:
    FERNET_KEY_BYTES = get_fernet_key(FERNET_KEY)
    # Validate actual Fernet key correctness
    try:
        from cryptography.fernet import Fernet
        Fernet(FERNET_KEY_BYTES)
    except Exception as e:
        raise RuntimeError(
            'FERNET_KEY is invalid. It must be a URL-safe base64 32-byte key.\n'
            'Generate a valid key with: python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"'
        ) from e
except Exception:
    # Bubble up a helpful message for the operator
    raise
OTP_TTL_SECONDS = int(os.getenv('OTP_TTL', '300'))

# Initialize database
init_db()

@app.route('/health', methods=['GET'])
def health():
    token_set = bool((os.getenv('TELEGRAM_BOT_TOKEN') or '').strip())
    chat_set = bool((os.getenv('TELEGRAM_CHAT_ID') or '').strip())
    admin_set = bool((os.getenv('ADMIN_PASSWORD') or '').strip())
    dns_ok = True
    dns_err = None
    try:
        socket.getaddrinfo('api.telegram.org', 443)
    except Exception as e:
        dns_ok = False
        dns_err = str(e)
    return jsonify({
        'status': 'ok',
        'version': '3FA telebirr prototype',
        'telegram_bot_token_configured': token_set,
        'telegram_chat_id_env_set': chat_set,
        'telegram_dns_ok': dns_ok,
        'telegram_dns_error': dns_err,
        'admin_password_configured': admin_set,
        'telegram_hint': (
            'OTPs go to Telegram only if TELEGRAM_BOT_TOKEN is set and you linked /telegram '
            'or set TELEGRAM_CHAT_ID.'
            if not token_set else
            'Token OK; ensure TELEGRAM_CHAT_ID or /telegram link so the bot knows your chat.'
            if not chat_set else
            'Telegram env looks ready; restart app after changing .env.'
        ),
        'otp_never_in_browser_default': True,
        'expose_otp_in_api': _expose_otp_in_api(),
    }), 200

@app.route('/', methods=['GET'])
def index():
    return render_template('signup.html')

@app.route('/signup', methods=['GET'])
def signup_page():
    return render_template('signup.html')

@app.route('/login', methods=['GET'])
def login_page():
    return render_template('login.html', telegram_bot_username=_telegram_bot_username())


@app.route('/forgot-password', methods=['GET'])
def forgot_password_page():
    return render_template('forgot_password.html', telegram_bot_username=_telegram_bot_username())

@app.route('/transaction', methods=['GET'])
def transaction_page():
    return render_template('transaction.html')

@app.route('/telegram', methods=['GET'])
def telegram_page():
    return render_template('telegram.html', telegram_bot_username=_telegram_bot_username())

@app.route('/telegram-link', methods=['GET'])
def telegram_link_page():
    """Page shown immediately after signup. Shows bot link and polls for status."""
    return render_template('telegram-link.html', telegram_bot_username=_telegram_bot_username())

@app.route('/api/signup', methods=['POST'])
def endpoint_signup():
    try:
        data = request.json or {}
        username = (data.get('username') or '').strip()
        email = (data.get('email') or '').strip()
        phone = (data.get('phone') or '').strip()
        password = data.get('password') or ''

        if not username or not email or not phone or not password:
            return jsonify({'error': 'Username, email, phone, and password are required'}), 400
        if '@' not in email:
            return jsonify({'error': 'Email must include @ (e.g. you@mail.com)'}), 400
        email = email.lower()
        digits = ''.join(c for c in phone if c.isdigit())
        if len(digits) < 9:
            return jsonify({'error': 'Enter a valid phone number (at least 9 digits)'}), 400
        
        telegram_contact = f"@{username}_telegram"  # Default placeholder
        device_id = None  # Will be set during login
        password_hash, password_salt = hash_password(password)
        
        if create_user(username, email, phone, password_hash, password_salt, telegram_contact, device_id):
            # Auto-generate a one-time linking token for Telegram bot
            from database import generate_telegram_link_token
            link_token = generate_telegram_link_token(username)
            
            return jsonify({
                'message': 'User created successfully',
                'telegram_contact': telegram_contact,
                'link_token': link_token
            }), 201
        else:
            return jsonify({'error': 'Username or email already exists'}), 409
    except Exception as e:
        print(f"Signup error: {e}")
        return jsonify({'error': 'Internal server error'}), 500


FORGOT_PASSWORD_GENERIC = (
    'If those details match an account, an OTP has been sent to the linked Telegram contact.'
)


def _expose_otp_in_api() -> bool:
    """
    Dev-only. When enabled, OTPs may be returned in JSON responses so you can demo/login
    even if Telegram delivery is blocked by DNS/network.

    Set `EXPOSE_OTP_IN_RESPONSE=1` in `.env` and restart.
    """
    return (os.getenv('EXPOSE_OTP_IN_RESPONSE') or '').strip().lower() in ('1', 'true', 'yes')


def _otp_json_value(send_result: dict, otp: str):
    if _expose_otp_in_api():
        return otp
    return None


def _sanitize_send_result(send_result: dict) -> dict:
    """Strip embedded otp from send_result unless explicitly allowed (for API responses)."""
    out = dict(send_result)
    out.pop('otp', None)
    return out


def _telegram_delivery_chat_id(user: dict) -> Optional[str]:
    """Return stored Telegram chat id if set (unlink clears it)."""
    raw = user.get('telegram_chat_id')
    if raw is None:
        return None
    s = str(raw).strip()
    return s or None


def _require_telegram_linked(user: dict) -> Optional[str]:
    """Return the user's linked Telegram chat ID or None if not linked."""
    return _telegram_delivery_chat_id(user)


def _telegram_bot_username() -> str:
    """Bot handle without @ — for links and templates."""
    return (os.getenv('TELEGRAM_BOT_USERNAME') or 'thunderwomenbot').strip().lstrip('@')


def _admin_system_snapshot() -> dict:
    """Non-secret flags for admin dashboard (Telegram + OTP policy)."""
    tok = bool((os.getenv('TELEGRAM_BOT_TOKEN') or '').strip())
    chat_env = bool((os.getenv('TELEGRAM_CHAT_ID') or '').strip())
    fb = (os.getenv('ALLOW_TELEGRAM_CHAT_ID_FALLBACK') or '').strip().lower() in ('1', 'true', 'yes')
    dns_ok = True
    dns_err = None
    try:
        socket.getaddrinfo('api.telegram.org', 443)
    except Exception as e:
        dns_ok = False
        dns_err = str(e)
    return {
        'telegram_bot_token_configured': tok,
        'telegram_chat_id_env_set': chat_env,
        'allow_telegram_chat_id_fallback': fb,
        'telegram_dns_ok': dns_ok,
        'telegram_dns_error': dns_err,
        'telegram_bot_username': os.getenv('TELEGRAM_BOT_USERNAME', 'thunderwomenbot'),
        'expose_otp_in_api': False,
        'otp_policy': 'telegram_only_no_browser',
    }


@app.route('/api/forgot-password/request', methods=['POST'])
def endpoint_forgot_password_request():
    """Send a password-reset OTP after username + email verification (prototype)."""
    try:
        data = request.json or {}
        username = (data.get('username') or '').strip()
        email = (data.get('email') or '').strip().lower()
        phone = (data.get('phone') or '').strip()
        if not username or not email or not phone:
            return jsonify({'error': 'username, email and phone are required'}), 400

        def _phone_digits(p):
            return ''.join(c for c in (p or '') if c.isdigit())

        if len(_phone_digits(phone)) < 9:
            return jsonify({'error': 'Enter a valid phone number (at least 9 digits)'}), 400

        user = get_user(username)
        if (
            not user
            or (user.get('email') or '').lower() != email
            or _phone_digits(user.get('phone')) != _phone_digits(phone)
        ):
            # Same response whether missing or mismatch (limits account enumeration).
            return jsonify({'message': FORGOT_PASSWORD_GENERIC}), 200

        otp = request_otp(username)
        create_otp(user['id'], otp, int(time.time()) + OTP_TTL_SECONDS)
        chat_id = _telegram_delivery_chat_id(user)
        acct_phone = (user.get('phone') or '').strip() or 'not on file'
        body = f'Password reset for {username} (account phone {acct_phone}). telebirr OTP: {otp}'
        send_result = send_otp_to_telegram(
            user['telegram_contact'], otp, chat_id, message_body=body
        )
        try:
            print(f"[telegram] forgot-password send_result={send_result}")
        except Exception:
            pass
        payload = {
            'message': FORGOT_PASSWORD_GENERIC,
            'otp_send_result': _sanitize_send_result(send_result),
        }
        ov = _otp_json_value(send_result, otp)
        if ov is not None:
            payload['otp'] = ov
        return jsonify(payload), 200
    except Exception as e:
        print(f"Forgot password request error: {e}")
        return jsonify({'error': 'Internal server error'}), 500


@app.route('/api/forgot-password/confirm', methods=['POST'])
def endpoint_forgot_password_confirm():
    """Verify OTP and set a new password."""
    try:
        data = request.json or {}
        username = (data.get('username') or '').strip()
        otp = (data.get('otp') or '').strip()
        new_password = data.get('new_password') or ''
        if not username or not otp or not new_password:
            return jsonify({'error': 'username, otp and new_password are required'}), 400

        user = get_user(username)
        if not user:
            return jsonify({'error': 'Invalid or expired reset session'}), 401

        otp_record = get_otp(user['id'])
        if not otp_record or otp_record['otp'] != otp or int(time.time()) > otp_record['expires_at']:
            return jsonify({'error': 'OTP invalid or expired'}), 401

        password_hash, password_salt = hash_password(new_password)
        delete_otp(user['id'])
        if not update_password(username, password_hash, password_salt):
            return jsonify({'error': 'Could not update password'}), 500
        return jsonify({'message': 'Password updated. You can log in with your new PIN.'}), 200
    except Exception as e:
        print(f"Forgot password confirm error: {e}")
        return jsonify({'error': 'Internal server error'}), 500


@app.route('/api/request-otp', methods=['POST'])
def endpoint_request_otp():
    data = request.json or {}
    username = data.get('username')
    device_id = data.get('device_id')
    password = data.get('password')
    if not username or not device_id or not password:
        return jsonify({'error': 'username, password and device_id required'}), 400

    user = get_user(username)
    if not user:
        return jsonify({'error': 'invalid credentials'}), 401

    if not verify_password(user['password_hash'], user['password_salt'], password):
        return jsonify({'error': 'invalid credentials'}), 401

    # On first login, device_id will be None - set it now
    if user['device_id'] is None:
        update_device_id(username, device_id)
    # On subsequent logins, verify device_id matches
    elif user['device_id'] != device_id:
        return jsonify({'error': 'invalid device'}), 401

    chat_id = _require_telegram_linked(user)
    if not chat_id:
        return jsonify({
            'error': 'Telegram is not linked for this account',
            'details': 'Link your account at /telegram or call /api/telegram/link-chat-id with a numeric chat_id from @userinfobot.',
        }), 403

    otp = request_otp(username)
    create_otp(user['id'], otp, int(time.time()) + OTP_TTL_SECONDS)
    acct_phone = (user.get('phone') or '').strip() or 'not on file'
    send_result = send_otp_to_telegram(
        user['telegram_contact'],
        otp,
        chat_id,
        message_body=f'telebirr login OTP for {username} (account phone {acct_phone}): {otp}',
    )
    try:
        print(f"[telegram] login-otp send_result={send_result}")
    except Exception:
        pass
    body = {
        'message': 'OTP process completed',
        'social_media_contact': user['telegram_contact'],
        'otp_send_result': _sanitize_send_result(send_result),
    }
    ov = _otp_json_value(send_result, otp)
    if ov is not None:
        body['otp'] = ov
    return jsonify(body), 200

@app.route('/api/verify-otp', methods=['POST'])
def endpoint_verify_otp():
    data = request.json or {}
    username = data.get('username')
    otp = data.get('otp')
    if not username or not otp:
        return jsonify({'error': 'username and otp required'}), 400

    user = get_user(username)
    if not user:
        return jsonify({'error': 'invalid user'}), 401

    otp_record = get_otp(user['id'])
    if not otp_record or otp_record['otp'] != otp or int(time.time()) > otp_record['expires_at']:
        return jsonify({'error': 'OTP invalid or expired'}), 401

    delete_otp(user['id'])
    return jsonify({'message': 'OTP verified'}), 200

@app.route('/api/auth-token', methods=['POST'])
def endpoint_auth_token():
    data = request.json or {}
    username = data.get('username')
    password = data.get('password')
    otp = data.get('otp')
    device_id = data.get('device_id')
    if not username or not password or not otp or not device_id:
        return jsonify({'error': 'username, password, otp and device_id required'}), 400

    user = get_user(username)
    if not user:
        return jsonify({'error': 'invalid user'}), 401
    
    # Verify password
    if not verify_password(user['password_hash'], user['password_salt'], password):
        return jsonify({'error': 'invalid credentials'}), 401
    
    # Verify device (on first login, device was already set in request-otp)
    if user['device_id'] != device_id:
        return jsonify({'error': 'invalid device'}), 401
    
    # Verify OTP
    otp_record = get_otp(user['id'])
    if not otp_record or otp_record['otp'] != otp or int(time.time()) > otp_record['expires_at']:
        return jsonify({'error': 'OTP invalid or expired'}), 401
    
    delete_otp(user['id'])
    token = create_jwt_token(username, device_id, JWT_SECRET)
    return jsonify({
        'token': token,
        'phone': (user.get('phone') or '').strip(),
        'email': user.get('email'),
    }), 200

@app.route('/api/request-transaction-otp', methods=['POST'])
def endpoint_request_transaction_otp():
    data = request.json or {}
    username = data.get('username')
    device_id = data.get('device_id')
    amount = data.get('amount')
    receiver = data.get('receiver')
    if not username or not device_id:
        return jsonify({'error': 'username and device_id required'}), 400
    
    user = get_user(username)
    if not user or user['device_id'] != device_id:
        return jsonify({'error': 'invalid user or device'}), 401

    otp = request_otp(username)
    transaction_msg = f'Confirm transaction: {amount} ETB to {receiver}'
    create_otp(user['id'], otp, int(time.time()) + OTP_TTL_SECONDS)
    chat_id = _telegram_delivery_chat_id(user)
    acct_phone = (user.get('phone') or '').strip() or 'not on file'
    send_result = send_otp_to_telegram(
        user['telegram_contact'],
        otp,
        chat_id,
        message_body=f'{transaction_msg}. Account {username} ({acct_phone}). OTP: {otp}',
    )
    try:
        print(f"[telegram] txn-otp send_result={send_result}")
    except Exception:
        pass
    body = {
        'message': 'Transaction OTP sent to Telegram',
        'otp_send_result': _sanitize_send_result(send_result),
    }
    ov = _otp_json_value(send_result, otp)
    if ov is not None:
        body['otp'] = ov
    return jsonify(body), 200

@app.route('/api/secure-transaction', methods=['POST'])
def endpoint_secure_transaction():
    data = request.json or {}
    token = data.get('token')
    device_id = data.get('device_id')
    transaction_payload = data.get('transaction_payload')
    transaction_otp = data.get('transaction_otp')
    username = data.get('username')
    
    if not token or not device_id or not transaction_payload:
        return jsonify({'error': 'token, device_id and transaction_payload required'}), 400
    
    if not transaction_otp:
        return jsonify({'error': 'transaction_otp required'}), 400

    if not username:
        return jsonify({'error': 'username required'}), 400

    try:
        decoded = decode_jwt_token(token, JWT_SECRET)
    except Exception as err:
        return jsonify({'error': 'invalid token', 'details': str(err)}), 401

    if decoded.get('device_id') != device_id:
        return jsonify({'error': 'device mismatch detected'}), 401

    user = get_user(username)
    if not user:
        return jsonify({'error': 'user not found'}), 401
    
    otp_record = get_otp(user['id'])
    if not otp_record or otp_record['otp'] != transaction_otp or int(time.time()) > otp_record['expires_at']:
        return jsonify({'error': 'Transaction OTP invalid or expired'}), 401
    
    delete_otp(user['id'])
    telebirr_receipt = simulate_telebirr_payment(decoded['sub'], transaction_payload)
    if isinstance(transaction_payload, dict):
        try:
            record_transaction(
                username=decoded['sub'],
                transaction_id=str(telebirr_receipt.get('transaction_id', '')),
                amount=transaction_payload.get('amount'),
                total_amount=transaction_payload.get('total_amount'),
                fee=transaction_payload.get('fee'),
                receiver=str(transaction_payload.get('receiver', ''))[:500],
                recipient_name=str(transaction_payload.get('recipient_name', ''))[:200],
                purpose=(str(transaction_payload.get('purpose', ''))[:500] if transaction_payload.get('purpose') else None),
                transaction_type=str(transaction_payload.get('transaction_type', ''))[:64],
                status=str(telebirr_receipt.get('status', 'approved')),
                payload=transaction_payload,
            )
        except Exception as exc:
            print(f'Transaction history log error: {exc}')
    encrypted_transaction = encrypt_data(FERNET_KEY_BYTES, str(transaction_payload))
    decrypted_transaction = decrypt_data(FERNET_KEY_BYTES, encrypted_transaction)

    return jsonify({
        'message': 'transaction completed securely',
        'telebirr_receipt': telebirr_receipt,
        'user': decoded['sub'],
        'device_id': decoded['device_id'],
        'encrypted_transaction': encrypted_transaction,
        'decrypted_transaction': decrypted_transaction
    }), 200


@app.route('/api/my-transactions', methods=['GET'])
def endpoint_my_transactions():
    """Return recent transactions for the authenticated user."""
    try:
        auth_header = request.headers.get('Authorization') or ''
        if not auth_header.startswith('Bearer '):
            return jsonify({'error': 'missing or invalid token'}), 401
        token = auth_header.split(' ', 1)[1].strip()
        decoded = decode_jwt_token(token, JWT_SECRET)
        username = (decoded.get('sub') or '').strip()
        if not username:
            return jsonify({'error': 'invalid token'}), 401
        limit_raw = request.args.get('limit', '50')
        try:
            limit = max(1, min(200, int(limit_raw)))
        except Exception:
            limit = 50
        return jsonify({'transactions': list_transactions_for_user(username, limit)}), 200
    except Exception as e:
        print(f"My transactions error: {e}")
        return jsonify({'error': 'internal server error'}), 500

@app.route('/api/telegram/status', methods=['GET'])
def endpoint_telegram_status():
    """Get Telegram linking status for authenticated user."""
    try:
        auth_header = request.headers.get('Authorization')
        if not auth_header or not auth_header.startswith('Bearer '):
            return jsonify({'error': 'missing or invalid token'}), 401

        token = auth_header.split(' ')[1]
        decoded = decode_jwt_token(token, JWT_SECRET)
        if not decoded:
            return jsonify({'error': 'invalid token'}), 401

        user = get_user(decoded['sub'])
        if not user:
            return jsonify({'error': 'user not found'}), 404

        from database import get_telegram_link_status
        status = get_telegram_link_status(user['username'])

        return jsonify({
            'username': user['username'],
            'phone': (user.get('phone') or '').strip(),
            'telegram_linked': status['linked'],
            'telegram_chat_id': status['chat_id'],
        }), 200
    except Exception as e:
        print(f"Telegram status error: {e}")
        return jsonify({'error': 'internal server error'}), 500

@app.route('/api/telegram/generate-link', methods=['POST'])
def endpoint_generate_telegram_link():
    """Generate a Telegram linking token for authenticated user."""
    try:
        auth_header = request.headers.get('Authorization')
        if not auth_header or not auth_header.startswith('Bearer '):
            return jsonify({'error': 'missing or invalid token'}), 401

        token = auth_header.split(' ')[1]
        decoded = decode_jwt_token(token, JWT_SECRET)
        if not decoded:
            return jsonify({'error': 'invalid token'}), 401

        from database import generate_telegram_link_token
        link_token = generate_telegram_link_token(decoded['sub'])
        if not link_token:
            return jsonify({'error': 'failed to generate link token'}), 500

        # Create the Telegram bot link
        bot_u = _telegram_bot_username()
        link = f'https://t.me/{bot_u}?start={link_token}'

        return jsonify({
            'link': link,
            'token': link_token
        }), 200
    except Exception as e:
        print(f"Generate link error: {e}")
        return jsonify({'error': 'internal server error'}), 500


@app.route('/api/telegram/link-chat-id', methods=['POST'])
def endpoint_link_chat_id():
    """Link this web account to Telegram using your numeric chat id (from @userinfobot).

    Supports two modes:
    - Authenticated (JWT): link for currently signed-in user
    - First-time setup (no JWT): username + password + device_id + chat_id (only to enable per-user OTP delivery)
    """
    try:
        data = request.json or {}
        auth_header = request.headers.get('Authorization') or ''
        username = None

        if auth_header.startswith('Bearer '):
            token = auth_header.split(' ', 1)[1].strip()
            decoded = decode_jwt_token(token, JWT_SECRET)
            if not decoded:
                return jsonify({'error': 'invalid token'}), 401
            username = (decoded.get('sub') or '').strip()
            if not username:
                return jsonify({'error': 'invalid token'}), 401
            if not get_user(username):
                return jsonify({'error': 'user not found'}), 404
        else:
            # First-time setup mode (no JWT)
            username = (data.get('username') or '').strip()
            password = data.get('password') or ''
            device_id = (data.get('device_id') or '').strip()
            if not username or not password or not device_id:
                return jsonify({'error': 'username, password and device_id are required'}), 400

            user = get_user(username)
            if not user:
                return jsonify({'error': 'invalid credentials'}), 401
            if not verify_password(user['password_hash'], user['password_salt'], password):
                return jsonify({'error': 'invalid credentials'}), 401
            # Apply same device binding behavior as login: first time sets; later must match.
            if user.get('device_id') is None:
                update_device_id(username, device_id)
            elif user.get('device_id') != device_id:
                return jsonify({'error': 'invalid device'}), 401

        chat_id = (data.get('chat_id') or '').strip()
        if not chat_id:
            return jsonify({'error': 'chat_id required'}), 400
        try:
            int(chat_id)
        except ValueError:
            return jsonify({'error': 'chat_id must be numeric (from @userinfobot in Telegram)'}), 400

        if link_telegram_for_user(username, chat_id):
            try:
                send_telegram_message(
                    chat_id,
                    f'telebirr: your account is linked. OTPs will be sent to this chat. User: {username}',
                )
            except Exception:
                pass
            return jsonify({'message': 'Telegram linked', 'chat_id': chat_id}), 200
        return jsonify({'error': 'could not save link'}), 500
    except Exception as e:
        print(f"Link chat id error: {e}")
        return jsonify({'error': 'internal server error'}), 500


@app.route('/api/telegram/unlink', methods=['POST'])
def endpoint_unlink_telegram():
    """Unlink Telegram account for authenticated user."""
    try:
        auth_header = request.headers.get('Authorization')
        if not auth_header or not auth_header.startswith('Bearer '):
            return jsonify({'error': 'missing or invalid token'}), 401

        token = auth_header.split(' ')[1]
        decoded = decode_jwt_token(token, JWT_SECRET)
        if not decoded:
            return jsonify({'error': 'invalid token'}), 401

        from database import unlink_telegram_account
        success = unlink_telegram_account(decoded['sub'])
        if success:
            return jsonify({'message': 'Telegram account unlinked successfully'}), 200
        else:
            return jsonify({'error': 'failed to unlink account'}), 500
    except Exception as e:
        print(f"Unlink error: {e}")
        return jsonify({'error': 'internal server error'}), 500

@app.route('/api/telegram/generate-link-token', methods=['GET'])
def endpoint_telegram_generate_link_token():
    """Get the linking token for a user (used by telegram-link.html page)."""
    try:
        username = request.args.get('username', '').strip()
        if not username:
            return jsonify({'error': 'username required'}), 400
        
        user = get_user(username)
        if not user:
            return jsonify({'error': 'user not found'}), 404
        
        token = user.get('telegram_link_token')
        if not token:
            return jsonify({'error': 'no linking token available'}), 400
        
        return jsonify({
            'username': username,
            'token': token
        }), 200
    except Exception as e:
        print(f"Generate link token error: {e}")
        return jsonify({'error': 'internal server error'}), 500


@app.route('/api/telegram/link-status', methods=['GET'])
def endpoint_telegram_link_status():
    """Check if user's Telegram account is linked (for polling after webhook)."""
    try:
        username = request.args.get('username', '').strip()
        if not username:
            return jsonify({'error': 'username required'}), 400
        
        from database import get_telegram_link_status
        status = get_telegram_link_status(username)
        return jsonify({
            'username': username,
            'linked': status['linked'],
            'chat_id': status['chat_id']
        }), 200
    except Exception as e:
        print(f"Link status error: {e}")
        return jsonify({'error': 'internal server error'}), 500


@app.route('/api/telegram/webhook', methods=['POST'])
def endpoint_telegram_webhook():
    """Handle Telegram bot webhook for linking accounts."""
    try:
        data = request.json or {}
        message = data.get('message') or {}
        chat_raw = (message.get('chat') or {}).get('id')
        if chat_raw is None:
            return jsonify({'status': 'ignored'}), 200
        chat_id = str(chat_raw)
        text = (message.get('text') or '').strip()

        if text.startswith('/start'):
            parts = text.split(maxsplit=1)
            if len(parts) < 2:
                if chat_id:
                    send_telegram_message(
                        chat_id,
                        'Open the personal link from the telebirr website first, then tap Start here. '
                        'Or use “Paste chat ID” on the website if you run the app on localhost.',
                    )
                return jsonify({'status': 'need_token'}), 200
            link_token = parts[1].strip()
            from database import link_telegram_account
            username = link_telegram_account(link_token, chat_id)

            if username:
                success_msg = (
                    f'Linked to telebirr user: {username}. You will receive OTPs in this chat.'
                )
                send_telegram_message(chat_id, success_msg)
                return jsonify({'status': 'linked', 'username': username}), 200
            error_msg = 'Invalid or expired link token. Generate a new link on the website and try again.'
            send_telegram_message(chat_id, error_msg)
            return jsonify({'status': 'error', 'message': 'invalid token'}), 400

        return jsonify({'status': 'ignored'}), 200
    except Exception as e:
        print(f"Webhook error: {e}")
        return jsonify({'error': 'internal server error'}), 500

def _admin_password_configured() -> bool:
    return bool((os.getenv('ADMIN_PASSWORD') or '').strip())


def _admin_username_matches(given: str) -> bool:
    """If ADMIN_USERNAME is set in .env, login must supply the same value (strip only)."""
    expected = (os.getenv('ADMIN_USERNAME') or '').strip()
    if not expected:
        return True
    got = (given or '').strip()
    if len(expected) != len(got):
        return False
    return hmac.compare_digest(expected.encode('utf-8'), got.encode('utf-8'))


def _admin_password_matches(given: str) -> bool:
    expected = (os.getenv('ADMIN_PASSWORD') or '').strip()
    if not expected:
        return False
    a = hashlib.sha256((given or '').encode('utf-8')).digest()
    b = hashlib.sha256(expected.encode('utf-8')).digest()
    return hmac.compare_digest(a, b)


@app.route('/admin', methods=['GET'])
def admin_page():
    return render_template('admin.html')


@app.route('/api/admin/login', methods=['POST'])
def endpoint_admin_login():
    if not _admin_password_configured():
        return jsonify({'error': 'Admin is not configured. Set ADMIN_PASSWORD in .env and restart.'}), 503
    data = request.json or {}
    username = data.get('username')
    pwd = data.get('password') or ''
    if not _admin_username_matches(username if username is not None else ''):
        return jsonify({'error': 'Invalid username or password'}), 401
    if _admin_password_matches(pwd):
        session.permanent = True
        session['admin_authenticated'] = True
        return jsonify({'message': 'ok'}), 200
    return jsonify({'error': 'Invalid username or password'}), 401


@app.route('/api/admin/logout', methods=['POST'])
def endpoint_admin_logout():
    session.pop('admin_authenticated', None)
    return jsonify({'message': 'logged out'}), 200


@app.route('/api/admin/overview', methods=['GET'])
def endpoint_admin_overview():
    if not _admin_password_configured():
        return jsonify({'error': 'Admin not configured'}), 503
    if not session.get('admin_authenticated'):
        return jsonify({'error': 'Login required'}), 401
    return jsonify({
        'transactions': list_transaction_history(300),
        'users': list_users_admin(500),
        'totals': {
            'users': count_users_total(),
            'transactions': count_transactions_total(),
        },
        'system': _admin_system_snapshot(),
    }), 200


def send_telegram_message(chat_id: str, message: str) -> None:
    """Send a plain-text message via Telegram bot (no Markdown — avoids usernames with _)."""
    # Reload .env at call-time so changes apply without server restart.
    try:
        from dotenv import load_dotenv
        load_dotenv(override=True)
    except Exception:
        pass
    token = (os.getenv('TELEGRAM_BOT_TOKEN') or '').strip()
    if token and requests:
        try:
            # Bypass env proxy settings (can block Telegram with 403 tunnel errors).
            session = requests.Session()
            session.trust_env = False
            api_url = f'https://api.telegram.org/bot{token}/sendMessage'
            payload = {'chat_id': chat_id, 'text': message}
            session.post(api_url, json=payload, timeout=15)
        except Exception as e:
            print(f"Failed to send Telegram message: {e}")

if __name__ == '__main__':
    port = int(os.getenv('PORT', '5000'))
    app.run(host='0.0.0.0', port=port, debug=False)
