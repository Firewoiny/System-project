# Demo Flow: telebirr 3-Factor Authentication Demo

All HTTP routes below use the **`/api/`** prefix. Use the same `PORT` from `.env` if it is different from `5000`.

## 0. Setup

Copy `.env.example` to `.env` and set at least `JWT_SECRET`, `FERNET_KEY`, and (for Telegram delivery) `TELEGRAM_BOT_TOKEN`. Optional values are `TELEGRAM_CHAT_ID`, `ADMIN_PASSWORD`, and `TELEGRAM_BOT_USERNAME` (for example `Kahsuberhebot`).

```bash
./venv/bin/python app.py
```

## 1. Sign up

```bash
curl -sS -X POST http://127.0.0.1:5000/api/signup \
  -H 'Content-Type: application/json' \
  -d '{"username":"demo_user","email":"demo@example.com","phone":"+251911000000","password":"SecurePin2026!"}'
```

## 2. Request login OTP (PIN is verified first)

```bash
curl -sS -X POST http://127.0.0.1:5000/api/request-otp \
  -H 'Content-Type: application/json' \
  -d '{"username":"demo_user","password":"SecurePin2026!","device_id":"device_telebirr_001"}'
```

The JSON **does not** include the OTP by default (Telegram only). For local API testing without Telegram, set `EXPOSE_OTP_IN_RESPONSE=1` in `.env` temporarily (never in production).

## 3. Get JWT (login OTP + password + device)

```bash
curl -sS -X POST http://127.0.0.1:5000/api/auth-token \
  -H 'Content-Type: application/json' \
  -d '{
    "username": "demo_user",
    "password": "SecurePin2026!",
    "otp": "REPLACE_OTP",
    "device_id": "device_telebirr_001"
  }'
```

Save the returned `"token"`.

## 4. Request transaction OTP

```bash
curl -sS -X POST http://127.0.0.1:5000/api/request-transaction-otp \
  -H 'Content-Type: application/json' \
  -d '{
    "username": "demo_user",
    "device_id": "device_telebirr_001",
    "amount": 152.5,
    "receiver": "+251911222333",
    "transaction_type": "transfer"
  }'
```

## 5. Complete secure transaction

Use the same `device_id`, JWT from step 3, and the transaction OTP from step 4 (or demo `otp` if simulated).

```bash
curl -sS -X POST http://127.0.0.1:5000/api/secure-transaction \
  -H 'Content-Type: application/json' \
  -d '{
    "token": "<JWT_FROM_STEP_3>",
    "username": "demo_user",
    "device_id": "device_telebirr_001",
    "transaction_otp": "REPLACE_TX_OTP",
    "transaction_payload": {
      "amount": 150,
      "fee": 2.5,
      "total_amount": 152.5,
      "receiver": "+251911222333",
      "recipient_name": "Jane Doe",
      "purpose": "Test payment",
      "transaction_type": "transfer",
      "invoice": "INV-2026-04"
    }
  }'
```

The server records completed transfers in SQLite (`transactions` table) for **`/admin`** when `ADMIN_PASSWORD` is set.

## 6. Health / config flags

```bash
curl -sS http://127.0.0.1:5000/health
```

Check `telegram_bot_token_configured`, `admin_password_configured`, etc.
