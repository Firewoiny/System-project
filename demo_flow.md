# Demo Flow: 3FA Telebirr Prototype

This guide shows the prototype flow from login to secure transaction.

## 1. Start the App

```bash
export FLASK_ENV=development
export JWT_SECRET='supersecretkey123'
export FERNET_KEY='REPLACE_WITH_BASE64_KEY'
python app.py
```

## 2. Request an OTP

```bash
curl -X POST http://127.0.0.1:5000/request-otp \
  -H 'Content-Type: application/json' \
  -d '{"username": "demo_user", "device_id": "device_telebirr_001"}'
```

Expected response includes the OTP and the linked social media contact.

## 3. Verify the OTP

```bash
curl -X POST http://127.0.0.1:5000/verify-otp \
  -H 'Content-Type: application/json' \
  -d '{"username": "demo_user", "otp": "123456"}'
```

Replace `123456` with the OTP returned from step 2.

## 4. Request a JWT Token

```bash
curl -X POST http://127.0.0.1:5000/auth-token \
  -H 'Content-Type: application/json' \
  -d '{
    "username": "demo_user",
    "password": "SecurePin2026!",
    "otp": "123456",
    "device_id": "device_telebirr_001"
  }'
```

The response returns a JWT token that is bound to `device_telebirr_001`.

## 5. Perform a Secure Transaction

```bash
curl -X POST http://127.0.0.1:5000/secure-transaction \
  -H 'Content-Type: application/json' \
  -d '{
    "token": "<JWT_TOKEN>",
    "device_id": "device_telebirr_001",
    "transaction_payload": {
      "amount": 150,
      "receiver": "TelebirrMerchant123",
      "invoice": "INV-2026-04"
    }
  }'
```

The server verifies the token, checks device binding, encrypts the payload, and returns the encrypted/decrypted transaction payload.
