# 🚀 Telebirr 3FA Production Deployment Guide

## Quick Start (Choose Your Platform)

### 🚂 **RAILWAY (Recommended - Easiest)**
```bash
# 1. Install Railway CLI
npm install -g @railway/cli

# 2. Run deployment script
bash deploy-railway.sh

# 3. Set webhook when prompted
python3 setup_webhook.py
```

**Pros:** 5-minute setup, automatic SSL, free to start  
**Best for:** Startups, testing, quick deployment

---

### 🦸 **HEROKU (Good Alternative)**
```bash
# 1. Install Heroku CLI
brew install heroku/brew/heroku

# 2. Run deployment script
bash deploy-heroku.sh

# 3. Set webhook
python3 setup_webhook.py
```

**Pros:** Familiar platform, easy scaling  
**Best for:** Rapid prototyping, teams familiar with Heroku

---

### 💧 **DIGITALOCEAN (Most Professional)**
```bash
# 1. Create Ubuntu 22.04 Droplet ($5-6/month)
# 2. SSH into your droplet
ssh root@your_ip

# 3. Run deployment script
bash deploy-digitalocean.sh

# 4. Answer prompts for domain and tokens
```

**Pros:** Full control, best performance, professional  
**Best for:** Production systems, custom requirements

---

## 📋 Deployment Checklist

Before deploying, ensure you have:

- [ ] Telegram bot created (@Kahsuberhebot)
- [ ] Bot token: set in `.env` / host secrets only (never commit the real value)
- [ ] JWT_SECRET generated (use: `openssl rand -hex 32`)
- [ ] FERNET_KEY generated (from `crypto_utils.py`)
- [ ] Domain name (optional for Railway/Heroku, required for DigitalOcean)
- [ ] Git repository with your code

---

## Step-by-Step: Railway (Recommended)

### 1. Create Railway Account
```
https://railway.app
Sign up with GitHub
```

### 2. Connect Repository
- Click "New Project"
- Select "Deploy from GitHub repo"
- Select your Telebirr repository
- Authorize Railway

### 3. Set Environment Variables
In Railway Dashboard:
```
TELEGRAM_BOT_TOKEN = <paste from BotFather into .env only>
TELEGRAM_BOT_USERNAME = Kahsuberhebot
JWT_SECRET = (generate with: openssl rand -hex 32)
FERNET_KEY = (your fernet key from .env)
FLASK_ENV = production
```

### 4. Deploy
- Railway automatically detects Flask app
- Reads `Procfile`: `web: python3 app.py`
- Deploys automatically
- Gets URL like: `telebirr-prod.up.railway.app`

### 5. Set Webhook
```bash
export WEBHOOK_URL=https://telebirr-prod.up.railway.app/api/telegram/webhook
python3 setup_webhook.py
```

Choose option 1 (Setup webhook)

### 6. Test
```bash
curl https://telebirr-prod.up.railway.app/health
# Should return: {"status": "ok", "version": "3FA Telebirr prototype"}
```

---

## Step-by-Step: DigitalOcean (Professional)

### 1. Create Droplet
```
1. Go to DigitalOcean.com
2. Create Droplet
3. OS: Ubuntu 22.04
4. Size: $5-6/month
5. Region: Closest to you
6. Add SSH key for secure access
```

### 2. Connect to Droplet
```bash
ssh root@your_droplet_ip
```

### 3. Run Setup Script
```bash
bash deploy-digitalocean.sh
# Answer prompts:
# - GitHub repo URL
# - TELEGRAM_BOT_TOKEN
# - JWT_SECRET
# - FERNET_KEY
# - Your domain (e.g., telebirr.com)
```

### 4. Point Domain to Droplet
In your domain registrar (Namecheap, GoDaddy, etc.):
```
Add A record:
Name: @
Points to: your_droplet_ip
```

### 5. Verify Setup
```bash
sudo systemctl status telebirr
sudo journalctl -u telebirr -f  # View logs
curl https://your-domain.com/health
```

### 6. Set Webhook
```bash
cd /home/ubuntu/telebirr-app
source venv/bin/activate
export WEBHOOK_URL=https://your-domain.com/api/telegram/webhook
python3 setup_webhook.py
```

---

## 🔐 Security Setup

### Environment Variables (Never commit to git!)
```env
# .env (add to .gitignore)
TELEGRAM_BOT_TOKEN=your_token_here
JWT_SECRET=your_secret_here
FERNET_KEY=your_fernet_key_here
FLASK_ENV=production
WEBHOOK_URL=https://your-domain.com/api/telegram/webhook
```

### SSL/HTTPS (Already configured in scripts)
- Railway: Automatic ✅
- Heroku: Automatic ✅
- DigitalOcean: Let's Encrypt (automatic renewal) ✅

### Firewall Rules
```bash
# DigitalOcean Firewall:
Inbound:
- HTTP (80) - from Anywhere
- HTTPS (443) - from Anywhere
- SSH (22) - from Your IP

Outbound:
- All traffic to Anywhere
```

---

## 📊 Monitoring & Logs

### Railway
```
Dashboard → Logs tab
Real-time logs visible
```

### Heroku
```bash
heroku logs --tail -a your-app-name
```

### DigitalOcean
```bash
sudo journalctl -u telebirr -f
tail -f /var/log/nginx/access.log
tail -f /var/log/nginx/error.log
```

---

## 🧪 Testing Deployment

After deployment, test the full flow:

```bash
# 1. Check health
curl https://your-domain.com/health

# 2. Check bot connection
curl https://api.telegram.org/bot{TOKEN}/getMe

# 3. Check webhook
curl https://api.telegram.org/bot{TOKEN}/getWebhookInfo

# 4. Manual test flow
# - Visit https://your-domain.com/telegram
# - Generate linking code
# - Open in Telegram
# - Send /start
# - Complete linking
# - Request OTP
# - Check if it arrives via Telegram!
```

---

## 🆘 Troubleshooting

### Issue: "Connection refused"
**Solution:** App is not running
```bash
# Check service status
systemctl status telebirr
# Restart
systemctl restart telebirr
# Check logs
journalctl -u telebirr -n 50
```

### Issue: "SSL certificate not valid"
**Solution:** Use HTTPS with valid certificate
```bash
# Check certificate
sudo certbot certificates
# Renew manually
sudo certbot renew --force-renewal
```

### Issue: "Webhook returns 403"
**Solution:** Check webhook URL matches your domain
```bash
curl -X POST https://api.telegram.org/bot{TOKEN}/setWebhook \
  -H 'Content-Type: application/json' \
  -d '{"url": "https://your-domain.com/api/telegram/webhook"}'
```

### Issue: "Database locked" errors
**Solution:** SQLite not good for production load
```
For production:
1. Migrate to PostgreSQL
2. Or: Use DigitalOcean managed database
3. Or: Use MongoDB Atlas for simpler setup
```

---

## 📈 Scaling for Production

### After your MVP works:

1. **Use PostgreSQL** instead of SQLite
   ```
   DigitalOcean Managed Database
   Railway PostgreSQL add-on
   Heroku Postgres
   ```

2. **Add Redis** for caching
   ```
   Faster OTP lookups
   Session management
   Rate limiting
   ```

3. **Set up monitoring**
   ```
   Sentry (error tracking)
   DataDog (performance)
   Grafana (metrics)
   ```

4. **Add load balancing**
   ```
   Multiple app instances
   Load balancer
   Auto-scaling
   ```

---

## 💡 Environment Variables Summary

```env
# Required
TELEGRAM_BOT_TOKEN=your_token
TELEGRAM_BOT_USERNAME=Kahsuberhebot
JWT_SECRET=strong_secret_32_chars
FERNET_KEY=your_fernet_key
FLASK_ENV=production
WEBHOOK_URL=https://your-domain.com/api/telegram/webhook

# Optional (defaults if not set)
PORT=5001
OTP_TTL=300
```

---

## 🔗 Useful Links

- **Railway:** https://railway.app
- **Heroku:** https://www.heroku.com
- **DigitalOcean:** https://www.digitalocean.com
- **Let's Encrypt:** https://letsencrypt.org
- **Telegram Bot API:** https://core.telegram.org/bots/api

---

## ✅ Deployment Success!

Your Telebirr 3FA system is now:
- ✅ Running in production
- ✅ Using HTTPS/SSL
- ✅ Connected to @Kahsuberhebot
- ✅ Receiving OTPs via Telegram
- ✅ Secure with 3-factor authentication

**Next steps:**
1. Monitor logs regularly
2. Set up backups
3. Plan scaling for growth
4. Collect user feedback
5. Iterate and improve

---

**Need help?** Check the logs, test endpoints, or debug with:
```bash
python3 monitor_bot.py
python3 test_telegram_integration.py
```

Happy deploying! 🚀
