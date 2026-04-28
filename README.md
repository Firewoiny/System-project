# SEC-PRJ-7F_25: Triple Factor Authentication for Social Media

## Project Title
Triple Factor Authentication for Social Media: Implementing OTP, Cryptotools, and JWT for Secure Telebirr Transactions

## Student Details
- Name: [Redacted]
- Matricola: [Redacted]
- Email: [Redacted]

## Short Description
This project designs a Triple Factor Authentication (3FA) system to secure mobile payments like Telebirr. The goal is to add a third security layer through social media OTPs and cryptographic tools, while using JWTs to tie transactions to an authorized device.

## Motivation
During a visit to Ethiopia, I saw how widely used Telebirr is and how risky it can be when only a phone and password protect an account. If an attacker steals the phone and knows the PIN, they can easily access funds. I want to demonstrate how a social media OTP and device-bound JWT can reduce this risk.

## Step-by-Step Technical Implementation

### Step 1: Something You Know
- Users provide a PIN/password.
- Passwords are hashed using PBKDF2 with SHA-256 so plain text passwords are never stored.
- The prototype stores a password hash and salt for comparison during login.

### Step 2: Something You Have
- An OTP is generated and associated with the user.
- The system simulates sending the OTP to the user’s linked social media channel (Telegram/WhatsApp).
- This reduces risk from SIM swap attacks because the OTP is not delivered via SMS.

### Step 3: Something Your Device IS
- After password and OTP verification, a JWT is issued.
- The JWT includes a `device_id` claim to bind the session to a specific device.
- Each secure transaction verifies that the token’s `device_id` matches the current device.

## Running the Prototype

1. Create a virtual environment:
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   ```
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Copy `.env.example` to `.env` and set values:
   ```bash
   cp .env.example .env
   ```
4. Generate a valid Fernet key if needed:
   ```python
   from cryptography.fernet import Fernet
   print(Fernet.generate_key().decode())
   ```
5. Set Telegram integration variables in `.env` if you want to use the real Telegram API:
   ```bash
   TELEGRAM_BOT_TOKEN=your_bot_token
   TELEGRAM_BOT_USERNAME=Kahsuberhebot
   TELEGRAM_CHAT_ID=your_chat_id_or_user_id
   ```
   The prototype will simulate Telegram delivery if these are not provided.
6. Start the app:
   ```bash
   ./venv/bin/python app.py
   ```
   The terminal prints the URL (often `http://127.0.0.1:5000`). If you set `PORT` in `.env`, use that port instead.

### Troubleshooting (“it doesn’t run”)

- **`RuntimeError: FERNET_KEY must be set`**: Copy `.env.example` to `.env` and set a real Fernet key (44-character base64 string). Generate one:

  ```bash
  ./venv/bin/python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
  ```

  Paste the output as `FERNET_KEY=...` in `.env`.

- **`ModuleNotFoundError: No module named 'flask'`**: You are using the wrong Python. Use `./venv/bin/python app.py` after `pip install -r requirements.txt` inside the venv.

- **Browser shows “cannot connect”**: Use the exact host and port from the terminal (`PORT` overrides the default).

### Feature checklist (everything wired in this repo)

| Area | What to configure |
|------|-------------------|
| Sign up | `username`, `email`, `phone` (9+ digits), `password` |
| Login | Step 1 sends OTP only after correct PIN (`/api/request-otp` includes `password`) |
| Telegram OTP | `TELEGRAM_BOT_TOKEN` + either link at `/telegram`, paste chat id from @userinfobot, or `TELEGRAM_CHAT_ID` in `.env` |
| Forgot password | Same `username`, `email`, and `phone` as signup |
| Transactions | After JWT login, transaction OTP then `/api/secure-transaction` (rows stored for **`/admin`**) |
| Admin | **`ADMIN_PASSWORD`** in `.env` → `/admin` shows totals, Telegram/OTP policy, users, transaction history |
| Demo API paths | All JSON APIs are under **`/api/...`** (see `demo_flow.md`) |

## Database

The prototype now uses SQLite for persistent storage:
- `telebirr.db` - Contains user accounts, OTP records, and **`transactions`** (completed transfers for admin history)
- User passwords are hashed and salted
- OTP codes are stored temporarily with expiration times
- Device IDs are stored after first login (browser-generated)

## Device ID Explanation

The **Device ID** is generated in the client (browser) and stored in `localStorage`. On first login, the backend saves it for that user and then enforces it on future logins/transactions. It serves as the third authentication factor ("Something Your Device IS") and ensures that:

- JWT tokens are bound to a specific device
- Even if credentials are stolen, tokens won't work on different devices
- Each device gets a unique identifier for security tracking

## Telegram Integration

Currently simplified for prototype:
- **Local dev:** use **Telegram → link by numeric Id** on `/telegram` (`@userinfobot`). Deep-link `/start` only completes if **Telegram webhook** reaches your server (not typical on raw localhost).
- Telegram contact is auto-assigned during signup (`@{username}_telegram`)
- OTPs are sent via simulation or real Telegram API if configured
- **Future enhancement**: Implement Telegram OAuth/bot linking for real user verification

## Web Pages

- `/` or `/signup` - User registration
- `/login` - User login with 2FA
- `/transaction` - Secure transaction page with additional OTP
- `/admin` - Admin audit: **DB totals**, **Telegram/OTP policy flags**, user list (email/phone/Telegram), **completed transaction history** (set `ADMIN_PASSWORD` in `.env`, restart)

## API Endpoints

- `POST /api/signup` - Create new user account (`username`, `email`, `phone`, `password`)
- `POST /api/request-otp` - After correct PIN: request login OTP (body: `username`, `password`, `device_id`)
- `POST /api/auth-token` - Complete authentication (password + OTP)
- `POST /api/request-transaction-otp` - Request OTP for transaction
- `POST /api/secure-transaction` - Process secure transaction
- `POST /api/telegram/link-chat-id` - Link Telegram using numeric `chat_id` from @userinfobot (requires JWT)
- `POST /api/admin/login` / `POST /api/admin/logout` / `GET /api/admin/overview` - Admin session; overview includes `totals`, `system` (Telegram/OTP flags), `users`, `transactions` (requires `ADMIN_PASSWORD`)

## Notes
- This is a prototype: use a secure database, a real OTP gateway, and proper secret management for production.
- The Telebirr payment flow is simulated in this prototype via `telebirr_simulator.py`.
- Telegram OTP delivery is also currently simulated unless you provide a valid Telegram bot token and chat ID.
- **OTP privacy:** By default the web UI and JSON APIs **do not** show the OTP (only Telegram delivery). For broken Telegram during local dev, set `EXPOSE_OTP_IN_RESPONSE=1` temporarily — never ship that in production.
- Device binding with JWT adds a strong protection layer by ensuring the token only works on the authorized device.
