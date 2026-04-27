#!/usr/bin/env python3
"""
Monitor and log Telegram bot activity
"""

import time
import requests
import os
from dotenv import load_dotenv
from datetime import datetime

load_dotenv()

def monitor_bot():
    """Monitor bot status and recent updates"""
    token = os.getenv('TELEGRAM_BOT_TOKEN')

    if not token:
        print("❌ Bot token not found")
        return

    print("🤖 Telegram bot monitor")
    print("=" * 50)

    # Check bot info
    try:
        response = requests.get(f"https://api.telegram.org/bot{token}/getMe", timeout=10)
        if response.status_code == 200:
            bot_info = response.json()['result']
            print(f"Bot: @{bot_info['username']}")
            print(f"Name: {bot_info['first_name']}")
        else:
            print("❌ Bot offline")
            return
    except Exception as e:
        print(f"❌ Connection error: {e}")
        return

    # Check recent updates
    try:
        response = requests.get(f"https://api.telegram.org/bot{token}/getUpdates", timeout=10)
        if response.status_code == 200:
            updates = response.json()['result']
            print(f"\n📨 Recent updates: {len(updates)}")

            for update in updates[-5:]:  # Show last 5
                message = update.get('message', {})
                user = message.get('from', {})
                text = message.get('text', '')
                timestamp = datetime.fromtimestamp(message.get('date', 0))

                print(f"  {timestamp.strftime('%H:%M:%S')} - {user.get('username', 'unknown')}: {text[:50]}...")

        else:
            print("❌ Could not fetch updates")

    except Exception as e:
        print(f"❌ Error fetching updates: {e}")

if __name__ == "__main__":
    monitor_bot()