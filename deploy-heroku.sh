#!/bin/bash
# Quick deployment script for Heroku
# Usage: bash deploy-heroku.sh

set -e

echo "🚀 Telebirr 3FA Heroku Deployment Script"
echo "=========================================="

# Check if Heroku CLI is installed
if ! command -v heroku &> /dev/null; then
    echo "📦 Installing Heroku CLI..."
    brew install heroku/brew/heroku
fi

# Login to Heroku
echo "🔐 Logging in to Heroku..."
heroku login

# Create app
read -p "Enter app name (e.g., telebirr-3fa): " app_name
echo "📁 Creating Heroku app: $app_name"
heroku create "$app_name"

# Set environment variables
echo "🔑 Setting environment variables..."
read -p "Enter TELEGRAM_BOT_TOKEN: " token
read -p "Enter JWT_SECRET: " jwt
read -p "Enter FERNET_KEY: " fernet

heroku config:set TELEGRAM_BOT_TOKEN="$token" -a "$app_name"
heroku config:set JWT_SECRET="$jwt" -a "$app_name"
heroku config:set FERNET_KEY="$fernet" -a "$app_name"
heroku config:set TELEGRAM_BOT_USERNAME="Kahsuberhebot" -a "$app_name"
heroku config:set FLASK_ENV="production" -a "$app_name"

# Deploy
echo "🚀 Deploying to Heroku..."
git push heroku main

# Get deployment URL
echo ""
echo "✅ Deployment complete!"
echo ""
echo "🌐 Your app is now live at:"
heroku domains -a "$app_name"

# Get webhook URL
echo ""
echo "📝 Add to your .env:"
echo "WEBHOOK_URL=https://${app_name}.herokuapp.com/api/telegram/webhook"

echo ""
echo "🔗 Next step: Set up webhook with:"
echo "python3 setup_webhook.py"
