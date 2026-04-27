#!/usr/bin/env python3
"""
Test script for Telegram bot integration with 3FA Telebirr system
"""

import os
import json
from dotenv import load_dotenv
from app import app
from database import init_db, create_user, get_user, generate_telegram_link_token, link_telegram_account

# Load environment variables
load_dotenv()

def test_telegram_integration():
    print("🤖 Telegram bot integration test")
    print("=" * 50)

    # Initialize database
    init_db()

    with app.test_client() as client:
        # Test 1: Create a test user
        print("\n1️⃣ Creating test user...")
        signup_data = {
            'username': 'telegram_test',
            'email': 'telegram@test.com',
            'telegram_username': 'testuser',
            'password': 'testpass123'
        }

        response = client.post('/api/signup',
                             data=json.dumps(signup_data),
                             content_type='application/json')
        print(f"Signup status: {response.status_code}")
        if response.status_code == 201:
            print("✅ User created successfully")
        else:
            print(f"❌ Signup failed: {response.get_json()}")

        # Test 2: Request OTP first (skip device validation for test)
        print("\n2️⃣ Requesting OTP for login...")
        otp_request_data = {
            'username': 'telegram_test',
            'device_id': 'test-device-123',
            'password': 'testpass123',
        }

        response = client.post('/api/request-otp',
                             data=json.dumps(otp_request_data),
                             content_type='application/json')
        if response.status_code == 200:
            otp_data = response.get_json()
            print("✅ OTP requested successfully")
            print(f"OTP send result: {otp_data['otp_send_result']['status']}")
            # Get the OTP from the response (in simulation mode)
            otp_code = otp_data['otp_send_result'].get('otp', '123456')  # Default for testing
        else:
            print(f"❌ OTP request failed: {response.get_json()}")
            # Try to continue anyway for testing
            otp_code = '123456'

        # Test 3: Now login with OTP
        print("\n3️⃣ Logging in with OTP...")
        login_data = {
            'username': 'telegram_test',
            'password': 'testpass123',
            'otp': otp_code,
            'device_id': 'test-device-123'
        }

        response = client.post('/api/auth-token',
                             data=json.dumps(login_data),
                             content_type='application/json')
        if response.status_code == 200:
            token_data = response.get_json()
            auth_token = token_data['token']
            print("✅ Login successful, got auth token")
        else:
            print(f"❌ Login failed: {response.get_json()}")
            return

        # Test 4: Check Telegram status
        print("\n4️⃣ Checking Telegram status...")
        headers = {'Authorization': f'Bearer {auth_token}'}
        response = client.get('/api/telegram/status', headers=headers)
        if response.status_code == 200:
            status = response.get_json()
            print(f"Telegram linked: {status['telegram_linked']}")
            print("✅ Status check successful")
        else:
            print(f"❌ Status check failed: {response.get_json()}")

        # Test 5: Generate linking token
        print("\n5️⃣ Generating Telegram link token...")
        response = client.post('/api/telegram/generate-link', headers=headers)
        if response.status_code == 200:
            link_data = response.get_json()
            link_url = link_data['link']
            token = link_data['token']
            print(f"✅ Link generated: {link_url}")
            print(f"Token: {token}")
        else:
            print(f"❌ Link generation failed: {response.get_json()}")

        # Test 6: Simulate account linking
        print("\n6️⃣ Simulating account linking...")
        # This would normally happen when user clicks the link and bot receives /start
        chat_id = "123456789"  # Simulated chat ID
        username = link_telegram_account(token, chat_id)
        if username:
            print(f"✅ Account linked for user: {username}")
        else:
            print("❌ Account linking failed")

        # Test 7: Check updated status
        print("\n7️⃣ Checking updated Telegram status...")
        response = client.get('/api/telegram/status', headers=headers)
        if response.status_code == 200:
            status = response.get_json()
            print(f"Telegram linked: {status['telegram_linked']}")
            print(f"Chat ID: {status['telegram_chat_id']}")
            print("✅ Status updated successfully")
        else:
            print(f"❌ Status check failed: {response.get_json()}")

        # Test 8: Test another OTP request (should use linked account)
        print("\n8️⃣ Testing OTP request with linked account...")
        otp_data = {
            'username': 'telegram_test',
            'device_id': 'test-device-123',
            'password': 'testpass123',
        }
        response = client.post('/api/request-otp',
                             data=json.dumps(otp_data),
                             content_type='application/json')
        if response.status_code == 200:
            otp_result = response.get_json()
            print("✅ OTP request successful")
            print(f"OTP send result: {otp_result['otp_send_result']['status']}")
            if 'otp' in otp_result['otp_send_result']:
                print(f"OTP: {otp_result['otp_send_result']['otp']}")
        else:
            print(f"❌ OTP request failed: {response.get_json()}")

    print("\n🎉 All tests completed!")
    print("\n📱 To test with real Telegram:")
    print("1. Start the app: python3 app.py")
    print("2. Visit: http://localhost:5000/telegram (or your PORT)")
    print("3. Generate a link and open it in Telegram")
    print("4. Send /start to your bot")
    print("5. Try requesting an OTP - it should arrive via Telegram!")

if __name__ == "__main__":
    test_telegram_integration()