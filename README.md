# SEC-PRJ-7F_25: telebirr 3-Factor Authentication Demo

## Project Title
Telebirr 3-Factor Authentication Demo: OTP, cryptography, and JWT for secure payment flows

## Student Details
- Name: [Redacted]
- Matricola: [Redacted]
- Email: [Redacted]

## Short Description
This project implements a three-factor authentication prototype for mobile payment accounts like Telebirr. It combines a PIN, Telegram OTP delivery, and a device-bound JWT session to protect both login and transaction approval.

## Motivation
I saw how widely used Telebirr is in Ethiopia and how vulnerable an account can become when only a PIN and phone are required. This project demonstrates a stronger login flow by adding Telegram OTP and device binding to reduce theft and unauthorized transactions.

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
   
   **For actual OTP delivery, see the "Telegram Setup" section below.**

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
- `/telegram` - Link Telegram chat ID to account
- `/admin` - Admin audit: **DB totals**, **Telegram/OTP policy flags**, user list (email/phone/Telegram), **completed transaction history** (set `ADMIN_PASSWORD` in `.env`, restart)

## Telegram Setup

### What is `@userinfobot`?
`@userinfobot` is an official Telegram bot that reveals your personal Telegram numeric chat ID. This ID is required for the app to send you OTPs via Telegram.

### How to get your Telegram chat ID (for end users)
1. Open Telegram
2. Search for and chat with **`@userinfobot`**
3. Send `/start`
4. The bot will reply with your numeric chat ID (example: `2312415998`)
5. Copy that number
6. Paste it into the app at `/telegram` or via `POST /api/telegram/link-chat-id`

### How to set up the Telegram bot (for administrators/developers)

**Step 1: Create a Telegram bot**
1. Chat with **`@BotFather`** on Telegram
2. Send `/newbot`
3. Follow the prompts to name your bot
4. BotFather will give you a `TELEGRAM_BOT_TOKEN` (example: `123456789:ABCDEFGHijklmnopqrstuvwxyz...`)

**Step 2: Set environment variables in `.env`**
```bash
TELEGRAM_BOT_TOKEN=123456789:ABCDEFGHijklmnopqrstuvwxyz...
TELEGRAM_BOT_USERNAME=your_bot_username
ALLOW_TELEGRAM_CHAT_ID_FALLBACK=1
EXPOSE_OTP_IN_RESPONSE=1  # Only for development/testing
```

**Step 3: Users link their chat ID**
- Users get their numeric chat ID from `@userinfobot`
- Users link it at `/telegram` on the web, or via API:
  ```bash
  curl -X POST http://localhost:5001/api/telegram/link-chat-id \
    -H "Authorization: Bearer YOUR_JWT_TOKEN" \
    -H "Content-Type: application/json" \
    -d '{"chat_id":"2312415998"}'
  ```
- Once linked, OTPs are sent to that chat

**Step 4: Production deployment**
- Disable `EXPOSE_OTP_IN_RESPONSE=1` so OTPs are not visible in API responses
- Set `TELEGRAM_BOT_TOKEN` via secure environment variables or secrets management
- Ensure the bot has permission to send messages in personal chats

### Troubleshooting Telegram delivery
- **"No Telegram chat target"**: User hasn't linked a Telegram chat ID yet. Link at `/telegram`.
- **Telegram API error 400 "chat not found"**: The chat ID doesn't exist or the bot can't reach it.
- **OTP not appearing in Telegram**: Check that the bot token is valid and the chat ID is numeric (from `@userinfobot`).
- **In development**: Set `EXPOSE_OTP_IN_RESPONSE=1` in `.env` to see OTPs in API responses while testing.

## API Endpoints

- `POST /api/signup` - Create new user account (`username`, `email`, `phone`, `password`)
- `POST /api/request-otp` - After correct PIN: request login OTP (body: `username`, `password`, `device_id`). **Requires Telegram to be linked.**
- `POST /api/auth-token` - Complete authentication (password + OTP)
- `POST /api/request-transaction-otp` - Request OTP for transaction
- `POST /api/secure-transaction` - Process secure transaction
- `POST /api/telegram/link-chat-id` - Link Telegram using numeric `chat_id` from @userinfobot (requires JWT or username/password/device_id)
- `GET /api/telegram/status` - Check Telegram linking status (requires JWT)
- `POST /api/admin/login` / `POST /api/admin/logout` / `GET /api/admin/overview` - Admin session; overview includes `totals`, `system` (Telegram/OTP flags), `users`, `transactions` (requires `ADMIN_PASSWORD`)

## Notes
- This is a prototype: use a secure database, a real OTP gateway, and proper secret management for production.
- The Telebirr payment flow is simulated in this prototype via `telebirr_simulator.py`.
- Telegram OTP delivery requires a valid Telegram bot token and linked user chat IDs. Without these, OTP delivery is simulated.
- **OTP privacy:** By default the web UI and JSON APIs **do not** show the OTP (only Telegram delivery). For broken Telegram during local dev, set `EXPOSE_OTP_IN_RESPONSE=1` temporarily — never ship that in production.
- Device binding with JWT adds a strong protection layer by ensuring the token only works on the authorized device.
