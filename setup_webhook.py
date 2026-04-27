#!/usr/bin/env python3
"""
Production webhook setup for Telegram bot (e.g. @Kahsuberhebot)
Run this to set up webhooks for production deployment
"""

import argparse
import os
import requests
from dotenv import load_dotenv

load_dotenv()

def setup_webhook(webhook_url=None):
    """Set up Telegram webhook for production"""
    token = os.getenv('TELEGRAM_BOT_TOKEN')
    webhook_url = webhook_url or os.getenv('WEBHOOK_URL')  # e.g., https://yourdomain.com/api/telegram/webhook

    if not token:
        print("❌ TELEGRAM_BOT_TOKEN not found")
        return

    if not webhook_url:
        webhook_url = input("Enter your production webhook URL (https://yourdomain.com/api/telegram/webhook): ").strip()

    if not webhook_url:
        print("❌ WEBHOOK_URL not set. Add to .env: WEBHOOK_URL=https://yourdomain.com/api/telegram/webhook")
        return

    url = f"https://api.telegram.org/bot{token}/setWebhook"
    data = {
        'url': webhook_url,
        'allowed_updates': ['message']
    }

    try:
        response = requests.post(url, json=data, timeout=30)
        result = response.json()

        if result.get('ok'):
            print("✅ Webhook set successfully!")
            print(f"URL: {webhook_url}")
        else:
            print(f"❌ Webhook setup failed: {result.get('description')}")

    except Exception as e:
        print(f"❌ Error setting webhook: {e}")

def remove_webhook():
    """Remove webhook (for development/polling mode)"""
    token = os.getenv('TELEGRAM_BOT_TOKEN')

    if not token:
        print("❌ TELEGRAM_BOT_TOKEN not found")
        return

    url = f"https://api.telegram.org/bot{token}/deleteWebhook"

    try:
        response = requests.post(url, timeout=30)
        result = response.json()

        if result.get('ok'):
            print("✅ Webhook removed (now using polling)")
        else:
            print(f"❌ Failed to remove webhook: {result.get('description')}")

    except Exception as e:
        print(f"❌ Error removing webhook: {e}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Telegram Webhook Manager")
    parser.add_argument("--url", help="Webhook URL to register with Telegram")
    args = parser.parse_args()

    if args.url:
        setup_webhook(args.url)
    else:
        print("🔧 Telegram Webhook Manager")
        print("1. Setup webhook (production)")
        print("2. Remove webhook (development)")

        choice = input("Choose option (1 or 2): ").strip()

        if choice == "1":
            setup_webhook()
        elif choice == "2":
            remove_webhook()
        else:
            print("Invalid choice")