import datetime
import uuid


def simulate_telebirr_payment(user_id: str, transaction_payload: dict) -> dict:
    """Simulate a Telebirr transaction and return a mock receipt."""
    transaction_id = uuid.uuid4().hex
    return {
        'transaction_id': transaction_id,
        'user': user_id,
        'status': 'approved',
        'amount': transaction_payload.get('amount'),
        'receiver': transaction_payload.get('receiver'),
        'invoice': transaction_payload.get('invoice'),
        'timestamp': datetime.datetime.utcnow().isoformat() + 'Z',
        'note': 'This is a simulated Telebirr transaction.'
    }
