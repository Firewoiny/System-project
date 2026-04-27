#!/bin/bash
# Production setup guide for DigitalOcean
# Run this on your Ubuntu 22.04 Droplet

set -e

echo "🚀 Telebirr 3FA DigitalOcean Setup"
echo "===================================="

# Update system
echo "📦 Updating system packages..."
sudo apt-get update
sudo apt-get upgrade -y

# Install Python and dependencies
echo "🐍 Installing Python and dependencies..."
sudo apt-get install -y python3-pip python3-venv python3-dev
sudo apt-get install -y nginx certbot python3-certbot-nginx
sudo apt-get install -y git supervisor

# Clone repository
echo "📁 Cloning repository..."
read -p "Enter your GitHub repo URL: " repo_url
cd /home/ubuntu
git clone "$repo_url" telebirr-app
cd telebirr-app

# Create virtual environment
echo "🐍 Setting up Python virtual environment..."
python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

# Install Gunicorn for production
echo "🚀 Installing Gunicorn..."
pip install gunicorn

# Create .env file
echo "🔑 Creating .env file..."
read -p "Enter TELEGRAM_BOT_TOKEN: " token
read -p "Enter JWT_SECRET: " jwt
read -p "Enter FERNET_KEY: " fernet
read -p "Enter your domain (e.g., telebirr.com): " domain

cat > .env << EOF
TELEGRAM_BOT_TOKEN=$token
TELEGRAM_BOT_USERNAME=Kahsuberhebot
JWT_SECRET=$jwt
FERNET_KEY=$fernet
FLASK_ENV=production
WEBHOOK_URL=https://$domain/api/telegram/webhook
EOF

# Set up SSL certificate
echo "🔒 Setting up SSL certificate..."
sudo certbot certonly --standalone -d "$domain"

# Create systemd service
echo "⚙️  Creating systemd service..."
sudo tee /etc/systemd/system/telebirr.service > /dev/null << EOF
[Unit]
Description=Telebirr 3FA Application
After=network.target

[Service]
User=ubuntu
WorkingDirectory=/home/ubuntu/telebirr-app
ExecStart=/home/ubuntu/telebirr-app/venv/bin/gunicorn -w 4 -b 127.0.0.1:5001 app:app
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

# Configure Nginx
echo "🌐 Configuring Nginx..."
sudo tee /etc/nginx/sites-available/telebirr > /dev/null << EOF
server {
    listen 80;
    server_name $domain;
    
    # Redirect to HTTPS
    return 301 https://\$server_name\$request_uri;
}

server {
    listen 443 ssl http2;
    server_name $domain;
    
    ssl_certificate /etc/letsencrypt/live/$domain/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/$domain/privkey.pem;
    
    # Security headers
    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
    add_header X-Frame-Options "SAMEORIGIN" always;
    add_header X-Content-Type-Options "nosniff" always;
    add_header X-XSS-Protection "1; mode=block" always;
    
    # Proxy to Gunicorn
    location / {
        proxy_pass http://127.0.0.1:5001;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_redirect off;
        
        # Timeouts
        proxy_connect_timeout 60s;
        proxy_send_timeout 60s;
        proxy_read_timeout 60s;
    }
}
EOF

# Enable Nginx config
sudo ln -sf /etc/nginx/sites-available/telebirr /etc/nginx/sites-enabled/
sudo rm -f /etc/nginx/sites-enabled/default

# Test Nginx config
echo "✅ Testing Nginx configuration..."
sudo nginx -t

# Enable and start services
echo "🚀 Starting services..."
sudo systemctl daemon-reload
sudo systemctl enable telebirr
sudo systemctl enable nginx
sudo systemctl start telebirr
sudo systemctl start nginx

# Renew SSL certificate automatically
echo "📅 Setting up automatic SSL renewal..."
sudo systemctl enable certbot.timer
sudo systemctl start certbot.timer

echo ""
echo "✅ Setup complete!"
echo ""
echo "🌐 Your app is now live at: https://$domain"
echo ""
echo "📝 Webhook setup:"
echo "WEBHOOK_URL=https://$domain/api/telegram/webhook"
echo ""
echo "🔗 To set up webhook, run:"
echo "cd /home/ubuntu/telebirr-app"
echo "source venv/bin/activate"
echo "python3 setup_webhook.py"
echo ""
echo "📊 Monitor your app with:"
echo "sudo journalctl -u telebirr -f"
echo ""
echo "🔧 Useful commands:"
echo "sudo systemctl restart telebirr    # Restart app"
echo "sudo systemctl stop telebirr       # Stop app"
echo "sudo systemctl status telebirr     # Check status"
