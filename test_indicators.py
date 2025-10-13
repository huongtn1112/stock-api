#!/usr/bin/env python3
"""
Test Technical Indicators APIs

Tests vertical format storage with all indicators.
"""

import asyncio
import sys
import httpx
from datetime import date, timedelta


BASE_URL = "http://localhost:8000"


async def test_1_health_check():
    """Test 1: Health check"""
    print("\n" + "="*80)
    print("TEST 1: Health Check")
    print("="*80)
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            response = await client.get(f"{BASE_URL}/indicators/health/status")
            print(f"Status: {response.status_code}")
            print(f"Response: {response.json()}")
            assert response.status_code == 200
            print("✅ PASSED")
            return True
        except Exception as e:
            print(f"❌ FAILED: {e}")
            return False


async def test_2_daily_single_symbol():
    """Test 2: Daily calculation for VCB"""
    print("\n" + "="*80)
    print("TEST 2: Daily Calculation (VCB only)")
    print("="*80)
    
    async with httpx.AsyncClient(timeout=300.0) as client:
        try:
            response = await client.get(
                f"{BASE_URL}/indicators/calculate-daily",
                params={"symbols": "VCB"}
            )
            
            print(f"Status: {response.status_code}")
            data = response.json()
            
            if response.status_code == 200:
                print(f"\n📊 Results:")
                results = data.get('results', {})
                print(f"  - Total Symbols: {results.get('total_symbols')}")
                print(f"  - Success: {results.get('success')}")
                print(f"  - Failed: {results.get('failed')}")
                print(f"  - Duration: {results.get('total_duration'):.2f}s")
                
                # Show VCB details
                vcb_details = results.get('details', {}).get('VCB', {})
                if vcb_details:
                    print(f"\n  VCB Details:")
                    print(f"    Status: {vcb_details.get('status')}")
                    print(f"    Records: {vcb_details.get('records')}")
                    print(f"    Duration: {vcb_details.get('duration'):.2f}s")
                
                print("\n✅ PASSED")
                return True
            else:
                print(f"❌ FAILED: {data}")
                return False
                
        except Exception as e:
            print(f"❌ FAILED: {e}")
            import traceback
            traceback.print_exc()
            return False


async def test_3_query_indicators():
    """Test 3: Query VCB indicators"""
    print("\n" + "="*80)
    print("TEST 3: Query Indicators for VCB (Latest 5)")
    print("="*80)
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            response = await client.get(
                f"{BASE_URL}/indicators/VCB",
                params={"limit": 5}
            )
            
            print(f"Status: {response.status_code}")
            data = response.json()
            
            if response.status_code == 200:
                print(f"\n📊 Results:")
                print(f"  Symbol: {data.get('symbol')}")
                print(f"  Count: {data.get('count')}")
                
                # Show first record
                indicators = data.get('indicators', [])
                if indicators:
                    print(f"\n  Latest Record ({indicators[0].get('date')}):")
                    ind = indicators[0]
                    print(f"    EMA 20: {ind.get('ema_20')}")
                    print(f"    EMA 50: {ind.get('ema_50')}")
                    print(f"    RSI 14: {ind.get('rsi_14')}")
                    print(f"    MACD: {ind.get('macd')}")
                    print(f"    Trend Strength: {ind.get('trend_strength')}")
                    print(f"    Signal Strength: {ind.get('signal_strength')}")
                    print(f"    Risk Assessment: {ind.get('risk_assessment')}")
                    
                    # Count non-null indicators
                    non_null = sum(1 for k, v in ind.items() if v is not None and k not in ['symbol', 'date'])
                    print(f"\n    Total Non-Null Indicators: {non_null}")
                
                print("\n✅ PASSED")
                return True
            else:
                print(f"❌ FAILED: {data}")
                return False
                
        except Exception as e:
            print(f"❌ FAILED: {e}")
            import traceback
            traceback.print_exc()
            return False


async def test_4_backdate_7_days():
    """Test 4: Backdate last 7 days for VCB"""
    print("\n" + "="*80)
    print("TEST 4: Backdate Last 7 Days (VCB only)")
    print("="*80)
    
    async with httpx.AsyncClient(timeout=600.0) as client:
        try:
            response = await client.get(
                f"{BASE_URL}/indicators/backdate",
                params={
                    "symbols": "VCB",
                    "lookback_days": 7
                }
            )
            
            print(f"Status: {response.status_code}")
            data = response.json()
            
            if response.status_code == 200:
                print(f"\n📊 Results:")
                results = data.get('results', {})
                print(f"  - From Date: {results.get('from_date')}")
                print(f"  - To Date: {results.get('to_date')}")
                print(f"  - Success: {results.get('success')}")
                print(f"  - Failed: {results.get('failed')}")
                print(f"  - Duration: {results.get('total_duration'):.2f}s")
                
                # Show VCB details
                vcb_details = results.get('details', {}).get('VCB', {})
                if vcb_details:
                    print(f"\n  VCB Details:")
                    print(f"    Status: {vcb_details.get('status')}")
                    print(f"    Records: {vcb_details.get('records')}")
                    print(f"    Duration: {vcb_details.get('duration'):.2f}s")
                
                print("\n✅ PASSED")
                return True
            else:
                print(f"❌ FAILED: {data}")
                return False
                
        except Exception as e:
            print(f"❌ FAILED: {e}")
            import traceback
            traceback.print_exc()
            return False


async def test_5_verify_database():
    """Test 5: Verify data in database"""
    print("\n" + "="*80)
    print("TEST 5: Verify Database (Check Vertical Format)")
    print("="*80)
    
    try:
        import asyncpg
        
        conn = await asyncpg.connect(
            "postgres://app:AVNS_jH9k03rs5ef6FzZG0Qc@api-trade-huongtr1112.b.aivencloud.com:22198/app?sslmode=require"
        )
        
        # Count total indicator values
        total = await conn.fetchval("SELECT COUNT(*) FROM vni.indicator_values WHERE symbol = 'VCB'")
        print(f"\n  Total VCB Indicator Values: {total}")
        
        # Count distinct dates
        dates = await conn.fetchval("SELECT COUNT(DISTINCT date) FROM vni.indicator_values WHERE symbol = 'VCB'")
        print(f"  Distinct Dates: {dates}")
        
        # Count distinct indicators
        indicators = await conn.fetchval("SELECT COUNT(DISTINCT indicator_name) FROM vni.indicator_values WHERE symbol = 'VCB'")
        print(f"  Distinct Indicators: {indicators}")
        
        # Sample data
        print(f"\n  Sample Data (Latest Date):")
        rows = await conn.fetch("""
            SELECT date, indicator_name, value_numeric, value_text
            FROM vni.indicator_values
            WHERE symbol = 'VCB'
            ORDER BY date DESC, indicator_name
            LIMIT 10
        """)
        
        for row in rows:
            val = row['value_text'] if row['value_text'] else row['value_numeric']
            print(f"    {row['date']} | {row['indicator_name']:20s} | {val}")
        
        await conn.close()
        
        print("\n✅ PASSED")
        return True
        
    except Exception as e:
        print(f"❌ FAILED: {e}")
        import traceback
        traceback.print_exc()
        return False


async def main():
    """Run all tests"""
    print("\n" + "="*80)
    print("🧪 TECHNICAL INDICATORS API TEST SUITE")
    print("="*80)
    print(f"Base URL: {BASE_URL}")
    print(f"Note: Make sure server is running on port 8000!")
    
    tests = [
        ("Health Check", test_1_health_check),
        ("Daily Calculation (VCB)", test_2_daily_single_symbol),
        ("Query Indicators", test_3_query_indicators),
        ("Backdate 7 Days", test_4_backdate_7_days),
        ("Verify Database", test_5_verify_database),
    ]
    
    results = []
    for test_name, test_func in tests:
        try:
            result = await test_func()
            results.append((test_name, result))
        except Exception as e:
            print(f"\n❌ {test_name} crashed: {e}")
            import traceback
            traceback.print_exc()
            results.append((test_name, False))
    
    # Summary
    print("\n" + "="*80)
    print("📊 TEST SUMMARY")
    print("="*80)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for test_name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{status}: {test_name}")
    
    print(f"\nTotal: {passed}/{total} tests passed")
    
    if passed == total:
        print("\n🎉 ALL TESTS PASSED!")
        sys.exit(0)
    else:
        print(f"\n⚠️  {total - passed} test(s) failed")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
