# Project Report: Triple Factor Authentication for Telebirr

## Background
Telebirr has grown fast in Ethiopia, but its security model is still largely based on a phone number and a password. This project shows how a third authentication factor can make mobile payment transactions safer.

## Proposed 3FA Model
1. **Something You Know**
   - User enters a PIN/password.
   - The system uses cryptographic hashing so passwords are never stored as plain text.
2. **Something You Have**
   - OTP is delivered through a linked social media channel instead of SMS.
   - This reduces the risk of SIM swap and stolen mobile number attacks.
3. **Something Your Device IS**
   - The system issues a JWT tied to a device identifier.
   - Each transaction validates the device identifier against the token.

## System Design
- `crypto_utils.py` handles password hashing, verification, and strong payload encryption.
- `otp_utils.py` generates and validates OTPs against a short time window.
- `jwt_utils.py` issues and decodes tokens that carry the user identity and device binding.
- `app.py` provides a Flask prototype showing the authentication and transaction flows.

## Security Advantages
- Password hashing prevents credentials from being stolen in plain text.
- Social media OTP delivery adds a second factor outside the phone SIM.
- Device-bound JWT ensures an attacker cannot use a stolen token from a different device.

## Data Analyst Perspective
- The model demonstrates risk reduction by isolating three separate trust factors.
- It enables analysis of attack vectors such as credential theft, SIM swap, and token replay.
- The prototype can be extended with logging and metrics to measure authentication failures and fraud signals.

## Future Work
- Replace in-memory stores with a secure database.
- Integrate a real SMS/Telegram/WhatsApp OTP gateway.
- Add rate limiting, account lockouts, and anomaly detection.
- Use a dedicated key-management service for JWT and encryption keys.
