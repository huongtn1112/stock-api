#!/usr/bin/env python3
"""Quick test script for the API"""
import requests
import json
import time

BASE_URL = "http://localhost:8000"

def test_health():
    """Test health endpoint"""
    print("=" * 60)
    print("TEST 1: Health Check")
    print("=" * 60)
    response = requests.get(f"{BASE_URL}/health")
    print(f"Status: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2)}")
    print()

def test_missing_dates():
    """Test missing dates endpoint"""
    print("=" * 60)
    print("TEST 2: Check Missing Dates for FPT")
    print("=" * 60)
    response = requests.get(
        f"{BASE_URL}/sync/missing/FPT",
        params={
            "from_date": "2024-01-01",
            "to_date": "2024-01-10"
        }
    )
    print(f"Status: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2)}")
    print()

def test_sync_single():
    """Test sync single symbol"""
    print("=" * 60)
    print("TEST 3: Sync FPT (2024-01-01 to 2024-01-10)")
    print("=" * 60)
    response = requests.post(
        f"{BASE_URL}/sync/symbol/FPT",
        json={
            "from_date": "2024-01-01",
            "to_date": "2024-01-10"
        }
    )
    print(f"Status: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2)}")
    print()

def test_sync_all():
    """Test sync all symbols"""
    print("=" * 60)
    print("TEST 4: Sync All Symbols (small date range)")
    print("=" * 60)
    response = requests.post(
        f"{BASE_URL}/sync/all",
        json={
            "from_date": "2024-10-10",
            "to_date": "2024-10-11",
            "parallel": True
        }
    )
    print(f"Status: {response.status_code}")
    data = response.json()
    print(f"Total symbols: {data.get('total', 0)}")
    print(f"Sample results (first 5):")
    for result in data.get('results', [])[:5]:
        print(f"  - {result['symbol']}: {result['status']} (inserted: {result.get('inserted', 0)})")
    print()

if __name__ == "__main__":
    print("\n🚀 Starting API Tests...\n")
    
    try:
        test_health()
        time.sleep(1)
        
        test_missing_dates()
        time.sleep(1)
        
        test_sync_single()
        time.sleep(2)
        
        test_sync_all()
        
        print("✅ All tests completed!")
        
    except requests.exceptions.ConnectionError:
        print("❌ Error: Cannot connect to server at http://localhost:8000")
        print("Please make sure the server is running: ./run_server.sh")
    except Exception as e:
        print(f"❌ Error: {e}")
