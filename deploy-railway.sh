#!/bin/bash
# Quick deployment script for Railway.app
# Usage: bash deploy-railway.sh

set -e

echo "🚀 Telebirr 3FA Railway Deployment Script"
echo "=========================================="

# Check if Railway CLI is installed
if ! command -v railway &> /dev/null; then
    echo "📦 Installing Railway CLI..."
    npm install -g @railway/cli
fi

# Login to Railway
echo "🔐 Logging in to Railway..."
railway login

# Initialize or link project
echo "📁 Setting up project..."
railway init

# Set environment variables
echo "🔑 Setting environment variables..."
read -p "Enter TELEGRAM_BOT_TOKEN: " token
read -p "Enter JWT_SECRET: " jwt
read -p "Enter FERNET_KEY: " fernet

railway variables set TELEGRAM_BOT_TOKEN="$token"
railway variables set JWT_SECRET="$jwt"
railway variables set FERNET_KEY="$fernet"
railway variables set TELEGRAM_BOT_USERNAME="Kahsuberhebot"
railway variables set FLASK_ENV="production"

# Deploy
echo "🚀 Deploying to Railway..."
railway up

# Get deployment URL
echo ""
echo "✅ Deployment complete!"
echo ""
echo "🌐 Your app is now live at:"
railway domain

# Get webhook URL
echo ""
echo "📝 Add this to your webhook setup:"
url=$(railway domain)
echo "WEBHOOK_URL=https://${url}/api/telegram/webhook"

echo ""
echo "🔗 Next step: Set up webhook with:"
echo "python3 setup_webhook.py"
