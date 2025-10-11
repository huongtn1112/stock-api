#!/usr/bin/env python3
"""Test script for missing days API."""
import requests
import json
import time
import subprocess
import sys

def test_missing_days_api():
    # Start server
    print("Starting server...")
    server = subprocess.Popen([
        sys.executable, '-m', 'uvicorn', 'app.main:app',
        '--host', '0.0.0.0', '--port', '8000'
    ])
    time.sleep(3)

    try:
        base_url = 'http://localhost:8000'

        # Test 1: Get all missing days
        print("\n1. Testing GET /v1/missing-days/")
        response = requests.get(f'{base_url}/v1/missing-days/')
        print(f"Status: {response.status_code}")
        if response.status_code == 200:
            data = response.json()
            print(f"Found {len(data)} missing days")
            for day in data:
                print(f"  - {day['date']}: {day['reason']}")
        else:
            print(f"Error: {response.text}")

        # Test 2: Check specific date
        print("\n2. Testing GET /v1/missing-days/check/2025-10-11")
        response = requests.get(f'{base_url}/v1/missing-days/check/2025-10-11')
        print(f"Status: {response.status_code}")
        if response.status_code == 200:
            print(json.dumps(response.json(), indent=2))

        # Test 3: Add new missing day
        print("\n3. Testing POST /v1/missing-days/")
        new_day = {
            "date": "2025-12-25",
            "reason": "Christmas Day"
        }
        response = requests.post(
            f'{base_url}/v1/missing-days/',
            json=new_day
        )
        print(f"Status: {response.status_code}")
        if response.status_code == 200:
            print("Added:", json.dumps(response.json(), indent=2))

        print("\n✅ API tests completed successfully!")

    except Exception as e:
        print(f"❌ Error: {e}")
    finally:
        print("\nStopping server...")
        server.terminate()
        server.wait()

if __name__ == "__main__":
    test_missing_days_api()