import json
import sqlite3
import os
from typing import Optional, Dict, Any, List

DB_PATH = os.path.join(os.path.dirname(__file__), 'telebirr.db')

def init_db():
    """Initialize the SQLite database and create tables."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Create users table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            password_salt TEXT NOT NULL,
            telegram_contact TEXT NOT NULL,
            telegram_chat_id TEXT,
            telegram_linked BOOLEAN DEFAULT FALSE,
            telegram_link_token TEXT,
            device_id TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    cursor.execute('PRAGMA table_info(users)')
    user_columns = {row[1] for row in cursor.fetchall()}
    if 'phone' not in user_columns:
        cursor.execute("ALTER TABLE users ADD COLUMN phone TEXT NOT NULL DEFAULT ''")
    
    # Create otps table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS otps (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            otp TEXT NOT NULL,
            expires_at INTEGER NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            transaction_id TEXT NOT NULL,
            amount REAL,
            total_amount REAL,
            fee REAL,
            receiver TEXT,
            recipient_name TEXT,
            purpose TEXT,
            transaction_type TEXT,
            status TEXT,
            payload_json TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    conn.commit()
    conn.close()

def create_user(
    username: str,
    email: str,
    phone: str,
    password_hash: str,
    password_salt: str,
    telegram_contact: str,
    device_id: Optional[str] = None,
) -> bool:
    """Create a new user in the database."""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO users (username, email, phone, password_hash, password_salt, telegram_contact, device_id)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (username, email, phone, password_hash, password_salt, telegram_contact, device_id))
        conn.commit()
        conn.close()
        return True
    except sqlite3.IntegrityError:
        return False

def get_user(username: str) -> Optional[Dict[str, Any]]:
    """Get user by username (column-safe via sqlite3.Row)."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM users WHERE username = ?', (username,))
    row = cursor.fetchone()
    conn.close()

    if not row:
        return None
    d = dict(row)
    d['telegram_linked'] = bool(d.get('telegram_linked'))
    d['telegram_chat_id'] = d.get('telegram_chat_id')
    d['telegram_link_token'] = d.get('telegram_link_token')
    d['device_id'] = d.get('device_id')
    d['phone'] = (d.get('phone') or '').strip()
    return d

def create_otp(user_id: int, otp: str, expires_at: int) -> None:
    """Store OTP in database."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('INSERT INTO otps (user_id, otp, expires_at) VALUES (?, ?, ?)', (user_id, otp, expires_at))
    conn.commit()
    conn.close()

def get_otp(user_id: int) -> Optional[Dict[str, Any]]:
    """Get the latest OTP for a user."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM otps WHERE user_id = ? ORDER BY created_at DESC LIMIT 1', (user_id,))
    row = cursor.fetchone()
    conn.close()
    
    if row:
        return {
            'id': row[0],
            'user_id': row[1],
            'otp': row[2],
            'expires_at': row[3],
            'created_at': row[4]
        }
    return None

def delete_otp(user_id: int) -> None:
    """Delete OTP for a user after verification."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('DELETE FROM otps WHERE user_id = ?', (user_id,))
    conn.commit()
    conn.close()
def update_password(username: str, password_hash: str, password_salt: str) -> bool:
    """Replace password hash and salt for an existing user."""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute(
            'UPDATE users SET password_hash = ?, password_salt = ? WHERE username = ?',
            (password_hash, password_salt, username),
        )
        ok = cursor.rowcount > 0
        conn.commit()
        conn.close()
        return ok
    except Exception:
        return False


def update_device_id(username: str, device_id: str) -> bool:
    """Update device_id for a user."""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute('UPDATE users SET device_id = ? WHERE username = ?', (device_id, username))
        conn.commit()
        conn.close()
        return True
    except Exception:
        return False

def generate_telegram_link_token(username: str) -> Optional[str]:
    """Generate a link token for Telegram integration."""
    import secrets
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        token = secrets.token_urlsafe(32)
        cursor.execute('UPDATE users SET telegram_link_token = ? WHERE username = ?', (token, username))
        conn.commit()
        conn.close()
        return token
    except Exception:
        return None

def link_telegram_account(token: str, chat_id: str) -> Optional[str]:
    """Link Telegram account using token and return username if successful."""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute('UPDATE users SET telegram_chat_id = ?, telegram_linked = TRUE, telegram_link_token = NULL WHERE telegram_link_token = ?', (chat_id, token))
        if cursor.rowcount > 0:
            # Get the username for the linked account
            cursor.execute('SELECT username FROM users WHERE telegram_chat_id = ?', (chat_id,))
            row = cursor.fetchone()
            conn.commit()
            conn.close()
            return row[0] if row else None
        conn.close()
        return None
    except Exception:
        return None

def get_telegram_link_status(username: str) -> Dict[str, Any]:
    """Get Telegram linking status for a user."""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute('SELECT telegram_linked, telegram_chat_id, telegram_link_token FROM users WHERE username = ?', (username,))
        row = cursor.fetchone()
        conn.close()
        if row:
            return {
                'linked': bool(row[0]),
                'chat_id': row[1],
                'link_token': row[2]
            }
        return {'linked': False, 'chat_id': None, 'link_token': None}
    except Exception:
        return {'linked': False, 'chat_id': None, 'link_token': None}

def record_transaction(
    username: str,
    transaction_id: str,
    amount: Optional[float],
    total_amount: Optional[float],
    fee: Optional[float],
    receiver: Optional[str],
    recipient_name: Optional[str],
    purpose: Optional[str],
    transaction_type: Optional[str],
    status: str,
    payload: Dict[str, Any],
) -> None:
    """Persist a completed (simulated) transaction for admin history."""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute(
            '''
            INSERT INTO transactions (
                username, transaction_id, amount, total_amount, fee,
                receiver, recipient_name, purpose, transaction_type, status, payload_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''',
            (
                username,
                transaction_id,
                amount,
                total_amount,
                fee,
                receiver,
                recipient_name,
                purpose,
                transaction_type,
                status,
                json.dumps(payload, default=str)[:8000],
            ),
        )
        conn.commit()
        conn.close()
    except Exception:
        pass


def list_transaction_history(limit: int = 200) -> List[Dict[str, Any]]:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute(
        '''
        SELECT id, username, transaction_id, amount, total_amount, fee, receiver,
               recipient_name, purpose, transaction_type, status, created_at
        FROM transactions
        ORDER BY id DESC
        LIMIT ?
        ''',
        (limit,),
    )
    rows = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return rows


def list_transactions_for_user(username: str, limit: int = 50) -> List[Dict[str, Any]]:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute(
        '''
        SELECT id, username, transaction_id, amount, total_amount, fee, receiver,
               recipient_name, purpose, transaction_type, status, created_at
        FROM transactions
        WHERE username = ?
        ORDER BY id DESC
        LIMIT ?
        ''',
        (username, limit),
    )
    rows = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return rows


def count_users_total() -> int:
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute('SELECT COUNT(*) FROM users')
        n = int(cursor.fetchone()[0])
        conn.close()
        return n
    except Exception:
        return 0


def count_transactions_total() -> int:
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute('SELECT COUNT(*) FROM transactions')
        n = int(cursor.fetchone()[0])
        conn.close()
        return n
    except Exception:
        return 0


def list_users_admin(limit: int = 500) -> List[Dict[str, Any]]:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute(
        '''
        SELECT id, username, email, phone, telegram_linked, telegram_chat_id, device_id, created_at
        FROM users
        ORDER BY id DESC
        LIMIT ?
        ''',
        (limit,),
    )
    rows = []
    for r in cursor.fetchall():
        d = dict(r)
        d['telegram_linked'] = bool(d.get('telegram_linked'))
        d['telegram_chat_id'] = d.get('telegram_chat_id')
        rows.append(d)
    conn.close()
    return rows


def link_telegram_for_user(username: str, chat_id: str) -> bool:
    """Attach a Telegram numeric chat_id to the user (same outcome as bot /start linking)."""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute(
            '''
            UPDATE users SET telegram_chat_id = ?, telegram_linked = TRUE, telegram_link_token = NULL
            WHERE username = ?
            ''',
            (str(chat_id).strip(), username),
        )
        ok = cursor.rowcount > 0
        conn.commit()
        conn.close()
        return ok
    except Exception:
        return False


def unlink_telegram_account(username: str) -> bool:
    """Unlink Telegram account for a user."""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute('UPDATE users SET telegram_chat_id = NULL, telegram_linked = FALSE, telegram_link_token = NULL WHERE username = ?', (username,))
        conn.commit()
        conn.close()
        return True
    except Exception:
        return False