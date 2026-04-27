#!/usr/bin/env python3
"""
WEBHOOK SETUP GUIDE FOR PRODUCTION DEPLOYMENT
Complete step-by-step guide for deploying Telebirr 3FA with Telegram webhooks
"""

WEBHOOK_SETUP_GUIDE = """
╔════════════════════════════════════════════════════════════════════════════╗
║          TELEGRAM WEBHOOK SETUP FOR PRODUCTION DEPLOYMENT                  ║
║                   Telebirr 3FA System                                       ║
╚════════════════════════════════════════════════════════════════════════════╝

## ❌ POLLING MODE (Current - Development Only)
- Bot continuously asks Telegram: "Do you have any updates for me?"
- Slow, inefficient, wastes battery/data
- Good for development, BAD for production

## ✅ WEBHOOK MODE (Production - Recommended)
- Telegram sends updates directly to your server
- Fast, efficient, real-time
- Professional approach used by real banks

════════════════════════════════════════════════════════════════════════════════

## STEP 1: CHOOSE A DEPLOYMENT PLATFORM

You have several options:

### Option A: HEROKU (Easiest for beginners) 🟣
- Free tier with limited uptime
- Easy GitHub integration
- Good for testing

### Option B: RAILWAY (Great alternative) 🚂
- Modern platform
- Pay-per-use pricing
- Free tier available

### Option C: DIGITAL OCEAN (Recommended) 💧
- $5-6/month for production
- Full control, professional
- Best cost/performance

### Option D: AWS / GOOGLE CLOUD (Enterprise)
- Pay-per-use
- Scalable
- Complex setup

════════════════════════════════════════════════════════════════════════════════

## STEP 2: GET A DOMAIN & SSL CERTIFICATE

Telegram REQUIRES HTTPS with a valid certificate.

### Option A: Use Railway/Heroku domains (Free)
- Railway gives you: yourapp.up.railway.app
- Heroku gives you: yourapp.herokuapp.com
- Certificates included automatically ✅

### Option B: Buy a domain (Recommended)
1. Buy from Namecheap, GoDaddy, etc. (~$1-3/year)
2. Point DNS to your server
3. Get free SSL from Let's Encrypt

Example domains:
- telebirr-pay.com
- your-startup.app
- mybank.tech

════════════════════════════════════════════════════════════════════════════════

## STEP 3: DEPLOY YOUR APP

### DEPLOYMENT OPTION 1: RAILWAY (Recommended) 🚂

1. Create account at railway.app
2. Connect your GitHub repository
3. Set environment variables:
   - TELEGRAM_BOT_TOKEN
   - TELEGRAM_BOT_USERNAME
   - JWT_SECRET
   - FERNET_KEY
   - WEBHOOK_URL (Railway will give you this)

4. Deploy with one click
5. Railway provides: https://yourapp.up.railway.app

### DEPLOYMENT OPTION 2: HEROKU

1. Install Heroku CLI: `brew install heroku`
2. Login: `heroku login`
3. Create app: `heroku create your-app-name`
4. Add Procfile to your project:
   ```
   web: python3 app.py
   ```
5. Set environment variables:
   ```bash
   heroku config:set TELEGRAM_BOT_TOKEN=your_token
   heroku config:set WEBHOOK_URL=https://your-app-name.herokuapp.com
   ```
6. Deploy: `git push heroku main`

### DEPLOYMENT OPTION 3: DIGITAL OCEAN (Most Professional)

1. Create account at digitalocean.com
2. Create new Droplet (Ubuntu 22.04, $5/month)
3. SSH into server: `ssh root@your_ip`
4. Install dependencies:
   ```bash
   apt-get update
   apt-get install python3-pip python3-venv nginx certbot
   ```
5. Clone your repo and set up:
   ```bash
   git clone your-repo
   cd your-repo
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```
6. Get SSL certificate:
   ```bash
   certbot certonly --standalone -d your-domain.com
   ```
7. Configure nginx as reverse proxy
8. Run app with gunicorn:
   ```bash
   gunicorn -w 4 -b 0.0.0.0:5001 app:app
   ```

════════════════════════════════════════════════════════════════════════════════

## STEP 4: SET UP WEBHOOK

Once deployed, set the webhook:

### Option A: Using the provided script (Easiest)

1. Add to your .env file:
   ```
   WEBHOOK_URL=https://your-domain.com/api/telegram/webhook
   ```

2. Run the webhook setup:
   ```bash
   python3 setup_webhook.py
   ```

3. Choose option 1 (Setup webhook)

### Option B: Manual setup with curl

```bash
curl -X POST https://api.telegram.org/bot{TOKEN}/setWebhook \
  -H 'Content-Type: application/json' \
  -d '{
    "url": "https://your-domain.com/api/telegram/webhook",
    "allowed_updates": ["message"]
  }'
```

### Option C: Verify webhook is set

```bash
curl https://api.telegram.org/bot{TOKEN}/getWebhookInfo
```

Expected response:
{
  "ok": true,
  "result": {
    "url": "https://your-domain.com/api/telegram/webhook",
    "has_custom_certificate": false,
    "pending_update_count": 0
  }
}

════════════════════════════════════════════════════════════════════════════════

## STEP 5: MONITOR YOUR DEPLOYMENT

Commands to check if everything is working:

### Check bot connectivity:
```bash
curl https://api.telegram.org/bot{TOKEN}/getMe
```

### Check webhook status:
```bash
curl https://api.telegram.org/bot{TOKEN}/getWebhookInfo
```

### View recent logs:
- Railway: Dashboard > Logs
- Heroku: `heroku logs --tail`
- Digital Ocean: `tail -f /var/log/app.log`

════════════════════════════════════════════════════════════════════════════════

## STEP 6: TEST END-TO-END FLOW

1. Visit: https://your-domain.com/telegram
2. Generate a link
3. Open it in Telegram
4. Send /start to your bot
5. Complete account linking
6. Request an OTP - it should arrive via Telegram!

════════════════════════════════════════════════════════════════════════════════

## QUICK COMPARISON TABLE

┌─────────────┬──────────┬─────────┬───────────┬────────────┐
│ Platform    │ Cost     │ Setup   │ SSL       │ Performance│
├─────────────┼──────────┼─────────┼───────────┼────────────┤
│ Railway     │ Free+    │ 5 min   │ ✅ Auto  │ ⭐⭐⭐  │
│ Heroku      │ Free     │ 10 min  │ ✅ Auto  │ ⭐⭐    │
│ DigitalOcean│ $5/mo    │ 30 min  │ ✅ Free  │ ⭐⭐⭐⭐ │
│ AWS         │ $5-50/mo │ 1 hour  │ ✅ Free  │ ⭐⭐⭐⭐⭐│
└─────────────┴──────────┴─────────┴───────────┴────────────┘

════════════════════════════════════════════════════════════════════════════════

## TROUBLESHOOTING

### Problem: Webhook returns 403 Forbidden
Solution: Check your firewall/security groups allow Telegram IPs

### Problem: Bot not receiving messages
Solution: Check webhook URL is correct:
curl https://api.telegram.org/bot{TOKEN}/getWebhookInfo

### Problem: SSL certificate invalid
Solution: Ensure using HTTPS with valid certificate
- Railway/Heroku: Automatic ✅
- DigitalOcean: Use Let's Encrypt ✅

### Problem: Updates not reaching app
Solution: Check webhook endpoint handler is correct

════════════════════════════════════════════════════════════════════════════════

## FILES YOU'LL NEED TO MODIFY

1. app.py
   - Already has webhook endpoint ✅
   - Update WEBHOOK_URL environment variable

2. .env
   - Add: WEBHOOK_URL=https://your-domain.com/api/telegram/webhook

3. Procfile (For Heroku/Railway)
   - Add: web: python3 app.py

4. requirements.txt
   - Already includes all dependencies ✅

════════════════════════════════════════════════════════════════════════════════

## SECURITY CHECKLIST

Before deploying to production:

✅ Never commit .env to git
✅ Use strong JWT_SECRET (32+ chars)
✅ Enable HTTPS only
✅ Set rate limiting
✅ Add request validation
✅ Use environment variables for secrets
✅ Enable CORS restrictions
✅ Monitor logs regularly
✅ Set up error alerts
✅ Regular backups of database

════════════════════════════════════════════════════════════════════════════════

## NEXT STEPS

1. Choose a platform (Railway recommended for ease)
2. Deploy your app
3. Get your WEBHOOK_URL from the platform
4. Add to .env: WEBHOOK_URL=https://your-domain.com/api/telegram/webhook
5. Run: python3 setup_webhook.py
6. Test the full flow
7. Monitor logs for any issues

════════════════════════════════════════════════════════════════════════════════
"""

if __name__ == "__main__":
    print(WEBHOOK_SETUP_GUIDE)
