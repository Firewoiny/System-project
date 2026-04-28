import hashlib
import hmac
import os
import time
from datetime import timedelta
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
    raise RuntimeError('FERNET_KEY must be set in environment or .env file')
FERNET_KEY_BYTES = get_fernet_key(FERNET_KEY)
OTP_TTL_SECONDS = int(os.getenv('OTP_TTL', '300'))

# Initialize database
init_db()

@app.route('/health', methods=['GET'])
def health():
    token_set = bool((os.getenv('TELEGRAM_BOT_TOKEN') or '').strip())
    chat_set = bool((os.getenv('TELEGRAM_CHAT_ID') or '').strip())
    admin_set = bool((os.getenv('ADMIN_PASSWORD') or '').strip())
    return jsonify({
        'status': 'ok',
        'version': '3FA Telebirr prototype',
        'telegram_bot_token_configured': token_set,
        'telegram_chat_id_env_set': chat_set,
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
    return render_template('login.html')


@app.route('/forgot-password', methods=['GET'])
def forgot_password_page():
    return render_template('forgot_password.html')

@app.route('/transaction', methods=['GET'])
def transaction_page():
    return render_template('transaction.html')

@app.route('/telegram', methods=['GET'])
def telegram_page():
    return render_template('telegram.html')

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
        
        # For prototype, assign a default Telegram contact
        # In production, this would be linked through Telegram OAuth/bot
        telegram_contact = f"@{username}_telegram"  # Default placeholder
        
        # Device ID will be generated on first login
        device_id = None  # Will be set during login
        
        password_hash, password_salt = hash_password(password)
        
        if create_user(username, email, phone, password_hash, password_salt, telegram_contact, device_id):
            return jsonify({'message': 'User created successfully', 'telegram_contact': telegram_contact}), 201
        else:
            return jsonify({'error': 'Username or email already exists'}), 409
    except Exception as e:
        print(f"Signup error: {e}")
        return jsonify({'error': 'Internal server error'}), 500


FORGOT_PASSWORD_GENERIC = (
    'If those details match an account, an OTP has been sent to the linked Telegram contact.'
)


def _expose_otp_in_api() -> bool:
    """If false (default), OTP is never returned in JSON — only delivered via Telegram."""
    return (os.getenv('EXPOSE_OTP_IN_RESPONSE') or '').strip().lower() in ('1', 'true', 'yes')


def _otp_json_value(send_result: dict, otp: str):
    """Optional dev-only: echo OTP in JSON when Telegram did not deliver."""
    if not _expose_otp_in_api():
        return None
    if send_result.get('status') in ('simulated', 'error'):
        return otp
    return None


def _sanitize_send_result(send_result: dict) -> dict:
    """Strip embedded otp from send_result unless explicitly allowed (for API responses)."""
    out = dict(send_result)
    if not _expose_otp_in_api():
        out.pop('otp', None)
    return out


def _admin_system_snapshot() -> dict:
    """Non-secret flags for admin dashboard (Telegram + OTP policy)."""
    tok = bool((os.getenv('TELEGRAM_BOT_TOKEN') or '').strip())
    chat_env = bool((os.getenv('TELEGRAM_CHAT_ID') or '').strip())
    return {
        'telegram_bot_token_configured': tok,
        'telegram_chat_id_env_set': chat_env,
        'telegram_bot_username': os.getenv('TELEGRAM_BOT_USERNAME', 'Kahsuberhebot'),
        'expose_otp_in_api': _expose_otp_in_api(),
        'otp_policy': 'telegram_only_no_browser' if not _expose_otp_in_api() else 'dev_json_fallback_enabled',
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
        chat_id = user.get('telegram_chat_id') if user.get('telegram_linked') else None
        acct_phone = (user.get('phone') or '').strip() or 'not on file'
        body = f'Password reset for {username} (account phone {acct_phone}). Telebirr OTP: {otp}'
        send_result = send_otp_to_telegram(
            user['telegram_contact'], otp, chat_id, message_body=body
        )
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

    otp = request_otp(username)
    create_otp(user['id'], otp, int(time.time()) + OTP_TTL_SECONDS)
    chat_id = user.get('telegram_chat_id') if user.get('telegram_linked') else None
    acct_phone = (user.get('phone') or '').strip() or 'not on file'
    send_result = send_otp_to_telegram(
        user['telegram_contact'],
        otp,
        chat_id,
        message_body=f'Telebirr 3FA login OTP for {username} (account phone {acct_phone}): {otp}',
    )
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
    chat_id = user.get('telegram_chat_id') if user.get('telegram_linked') else None
    acct_phone = (user.get('phone') or '').strip() or 'not on file'
    send_result = send_otp_to_telegram(
        user['telegram_contact'],
        otp,
        chat_id,
        message_body=f'{transaction_msg}. Account {username} ({acct_phone}). OTP: {otp}',
    )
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
        telegram_bot_username = os.getenv('TELEGRAM_BOT_USERNAME', 'Kahsuberhebot')
        link = f'https://t.me/{telegram_bot_username}?start={link_token}'

        return jsonify({
            'link': link,
            'token': link_token
        }), 200
    except Exception as e:
        print(f"Generate link error: {e}")
        return jsonify({'error': 'internal server error'}), 500


@app.route('/api/telegram/link-chat-id', methods=['POST'])
def endpoint_link_chat_id():
    """Link this web account to Telegram using your numeric chat id (from @userinfobot). Requires JWT."""
    try:
        auth_header = request.headers.get('Authorization')
        if not auth_header or not auth_header.startswith('Bearer '):
            return jsonify({'error': 'missing or invalid token'}), 401

        token = auth_header.split(' ')[1]
        decoded = decode_jwt_token(token, JWT_SECRET)
        if not decoded:
            return jsonify({'error': 'invalid token'}), 401

        username = decoded['sub']
        if not get_user(username):
            return jsonify({'error': 'user not found'}), 404

        data = request.json or {}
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
                    f'Telebirr 3FA: your account is linked. OTPs will be sent to this chat. User: {username}',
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
                        'Open the personal link from the Telebirr website first, then tap Start here. '
                        'Or use “Paste chat ID” on the website if you run the app on localhost.',
                    )
                return jsonify({'status': 'need_token'}), 200
            link_token = parts[1].strip()
            from database import link_telegram_account
            username = link_telegram_account(link_token, chat_id)

            if username:
                success_msg = (
                    f'Linked to Telebirr user: {username}. You will receive OTPs in this chat.'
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
    pwd = data.get('password') or ''
    if _admin_password_matches(pwd):
        session.permanent = True
        session['admin_authenticated'] = True
        return jsonify({'message': 'ok'}), 200
    return jsonify({'error': 'Invalid password'}), 401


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
    token = (os.getenv('TELEGRAM_BOT_TOKEN') or '').strip()
    if token and requests:
        try:
            api_url = f'https://api.telegram.org/bot{token}/sendMessage'
            payload = {'chat_id': chat_id, 'text': message}
            requests.post(api_url, json=payload, timeout=10)
        except Exception as e:
            print(f"Failed to send Telegram message: {e}")

if __name__ == '__main__':
    port = int(os.getenv('PORT', '5000'))
    app.run(host='0.0.0.0', port=port, debug=False)
