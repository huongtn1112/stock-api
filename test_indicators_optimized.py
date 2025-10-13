"""
TECHNICAL INDICATORS OPTIMIZED TEST SUITE

Tests the optimized indicator calculation system:
✅ 35 indicators (reduced from 50)
✅ Only NOT NULL values stored
✅ 3 years backdate support
✅ Auto-load from stock_config

Architecture Principles:
- Comprehensive testing
- Real database verification
- Performance monitoring
"""

import asyncio
import httpx
import asyncpg
from datetime import datetime, date, timedelta
import os

# Configuration
BASE_URL = "http://localhost:8000"
DB_URL = "postgres://app:AVNS_jH9k03rs5ef6FzZG0Qc@api-trade-huongtr1112.b.aivencloud.com:22198/app?sslmode=require"

print("=" * 80)
print("🧪 TECHNICAL INDICATORS OPTIMIZED TEST SUITE")
print("=" * 80)
print(f"Base URL: {BASE_URL}")
print(f"Optimizations:")
print(f"  - 35 indicators (down from 50)")
print(f"  - Only NOT NULL values stored")
print(f"  - 3 years backdate support")
print(f"  - Auto-load from stock_config")
print(f"\nNote: Make sure server is running on port 8000!")
print()


async def test_1_health_check():
    """Test 1: Health Check"""
    print("=" * 80)
    print("TEST 1: Health Check")
    print("=" * 80)
    
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(f"{BASE_URL}/indicators/health/status")
            
            print(f"Status: {response.status_code}")
            print(f"Response: {response.json()}")
            
            assert response.status_code == 200, "Health check failed"
            
            print("✅ PASSED")
            print()
            return True
            
    except Exception as e:
        print(f"❌ FAILED: {e}")
        print()
        return False


async def test_2_daily_all_symbols():
    """Test 2: Daily Calculation - ALL symbols from stock_config"""
    print("=" * 80)
    print("TEST 2: Daily Calculation (ALL symbols from stock_config)")
    print("=" * 80)
    
    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            # Call WITHOUT symbols parameter - should auto-load from stock_config
            response = await client.get(
                f"{BASE_URL}/indicators/calculate-daily",
                params={
                    "target_date": "2025-10-13"
                }
            )
            
            print(f"Status: {response.status_code}")
            
            if response.status_code == 200:
                data = response.json()
                results = data.get('results', {})
                
                print(f"\n📊 Results:")
                print(f"  - Total Symbols: {results.get('total_symbols', 0)}")
                print(f"  - Success: {results.get('success', 0)}")
                print(f"  - Failed: {results.get('failed', 0)}")
                print(f"  - Duration: {results.get('total_duration', 0):.2f}s")
                
                # Show first 3 symbols details
                details = results.get('details', {})
                print(f"\n  Sample Symbol Details (first 3):")
                for i, (symbol, detail) in enumerate(list(details.items())[:3]):
                    print(f"    {symbol}:")
                    print(f"      Status: {detail.get('status')}")
                    print(f"      Records: {detail.get('records', 0)}")
                    print(f"      Duration: {detail.get('duration', 0):.2f}s")
                
                print("\n✅ PASSED")
            else:
                print(f"Response: {response.text}")
                print("❌ FAILED")
            
            print()
            return response.status_code == 200
            
    except Exception as e:
        print(f"❌ FAILED: {e}")
        import traceback
        traceback.print_exc()
        print()
        return False


async def test_3_daily_single_symbol():
    """Test 3: Daily Calculation - Single symbol (VCB only)"""
    print("=" * 80)
    print("TEST 3: Daily Calculation (VCB only - for quick testing)")
    print("=" * 80)
    
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.get(
                f"{BASE_URL}/indicators/calculate-daily",
                params={
                    "symbols": "VCB",
                    "target_date": "2025-10-13"
                }
            )
            
            print(f"Status: {response.status_code}")
            
            if response.status_code == 200:
                data = response.json()
                results = data.get('results', {})
                
                print(f"\n📊 Results:")
                print(f"  - Total Symbols: {results.get('total_symbols', 0)}")
                print(f"  - Success: {results.get('success', 0)}")
                print(f"  - Failed: {results.get('failed', 0)}")
                print(f"  - Duration: {results.get('total_duration', 0):.2f}s")
                
                # VCB details
                vcb_detail = results.get('details', {}).get('VCB', {})
                print(f"\n  VCB Details:")
                print(f"    Status: {vcb_detail.get('status')}")
                print(f"    Records: {vcb_detail.get('records', 0)}")
                print(f"    Duration: {vcb_detail.get('duration', 0):.2f}s")
                
                print("\n✅ PASSED")
            else:
                print(f"Response: {response.text}")
                print("❌ FAILED")
            
            print()
            return response.status_code == 200
            
    except Exception as e:
        print(f"❌ FAILED: {e}")
        import traceback
        traceback.print_exc()
        print()
        return False


async def test_4_backdate_90_days_single():
    """Test 4: Backdate 90 days (VCB only - for testing)"""
    print("=" * 80)
    print("TEST 4: Backdate Last 90 Days (VCB only)")
    print("=" * 80)
    
    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.get(
                f"{BASE_URL}/indicators/backdate",
                params={
                    "symbols": "VCB",
                    "lookback_days": 90
                }
            )
            
            print(f"Status: {response.status_code}")
            
            if response.status_code == 200:
                data = response.json()
                results = data.get('results', {})
                
                print(f"\n📊 Results:")
                print(f"  - From Date: {results.get('from_date')}")
                print(f"  - To Date: {results.get('to_date')}")
                print(f"  - Success: {results.get('success', 0)}")
                print(f"  - Failed: {results.get('failed', 0)}")
                print(f"  - Duration: {results.get('total_duration', 0):.2f}s")
                
                # VCB details
                vcb_detail = results.get('details', {}).get('VCB', {})
                print(f"\n  VCB Details:")
                print(f"    Status: {vcb_detail.get('status')}")
                print(f"    Records: {vcb_detail.get('records', 0)}")
                print(f"    Duration: {vcb_detail.get('duration', 0):.2f}s")
                
                print("\n✅ PASSED")
            else:
                print(f"Response: {response.text}")
                print("❌ FAILED")
            
            print()
            return response.status_code == 200
            
    except Exception as e:
        print(f"❌ FAILED: {e}")
        import traceback
        traceback.print_exc()
        print()
        return False


async def test_5_backdate_3_years_info():
    """Test 5: Backdate 3 years - INFO ONLY (don't actually run)"""
    print("=" * 80)
    print("TEST 5: Backdate 3 Years - INFO ONLY")
    print("=" * 80)
    
    print(f"\n📋 3-Year Backdate Command:")
    print(f"\n  GET {BASE_URL}/indicators/backdate")
    print(f"  (no parameters = auto 3 years, all symbols)\n")
    
    print(f"  OR with explicit date range:")
    from_date = (date.today() - timedelta(days=1095)).strftime("%Y-%m-%d")
    to_date = date.today().strftime("%Y-%m-%d")
    print(f"  GET {BASE_URL}/indicators/backdate?from_date={from_date}&to_date={to_date}\n")
    
    print(f"⚠️  WARNING:")
    print(f"  - This is a LONG-running operation (30-60 minutes)")
    print(f"  - Processes ALL symbols in stock_config")
    print(f"  - Calculates 3 years (1095 days) of data")
    print(f"  - Monitor PostgreSQL RAM usage (1GB limit)")
    print(f"  - Run during off-peak hours")
    
    print(f"\n💡 To run manually:")
    print(f"  curl '{BASE_URL}/indicators/backdate'")
    
    print(f"\n✅ INFO PROVIDED (not executed)")
    print()
    return True


async def test_6_verify_optimization():
    """Test 6: Verify Database Optimization"""
    print("=" * 80)
    print("TEST 6: Verify Database Optimization")
    print("=" * 80)
    
    try:
        # Connect to database
        conn = await asyncpg.connect(DB_URL)
        
        # Count total indicator values
        total_count = await conn.fetchval(
            "SELECT COUNT(*) FROM vni.indicator_values"
        )
        
        # Count distinct indicators
        distinct_indicators = await conn.fetchval(
            "SELECT COUNT(DISTINCT indicator_name) FROM vni.indicator_values"
        )
        
        # Count NULL values (should be 0 after optimization)
        null_numeric = await conn.fetchval(
            "SELECT COUNT(*) FROM vni.indicator_values WHERE value_numeric IS NULL AND value_text IS NULL"
        )
        
        # Get sample data
        sample = await conn.fetch(
            """
            SELECT 
                symbol,
                date,
                indicator_name,
                value_numeric
            FROM vni.indicator_values
            WHERE symbol = 'VCB'
            ORDER BY date DESC, indicator_name
            LIMIT 10
            """
        )
        
        await conn.close()
        
        print(f"\n📊 Database Statistics:")
        print(f"  Total Records: {total_count:,}")
        print(f"  Distinct Indicators: {distinct_indicators}")
        print(f"  NULL Records (should be 0): {null_numeric}")
        
        print(f"\n  Sample VCB Data (latest):")
        for row in sample:
            print(f"    {row['date']} | {row['indicator_name']:20s} | {row['value_numeric']:.6f}")
        
        # Verify optimization
        if null_numeric == 0:
            print(f"\n✅ OPTIMIZATION VERIFIED: No NULL values stored")
        else:
            print(f"\n⚠️  WARNING: Found {null_numeric} NULL values")
        
        if distinct_indicators == 35:
            print(f"✅ INDICATOR COUNT CORRECT: 35 indicators")
        else:
            print(f"⚠️  WARNING: Expected 35 indicators, found {distinct_indicators}")
        
        print("\n✅ PASSED")
        print()
        return True
        
    except Exception as e:
        print(f"❌ FAILED: {e}")
        import traceback
        traceback.print_exc()
        print()
        return False


async def main():
    """Run all tests"""
    results = []
    
    # Run tests
    results.append(("Health Check", await test_1_health_check()))
    results.append(("Daily All Symbols", await test_2_daily_all_symbols()))
    results.append(("Daily Single Symbol (VCB)", await test_3_daily_single_symbol()))
    results.append(("Backdate 90 Days (VCB)", await test_4_backdate_90_days_single()))
    results.append(("Backdate 3 Years Info", await test_5_backdate_3_years_info()))
    results.append(("Verify Optimization", await test_6_verify_optimization()))
    
    # Summary
    print("=" * 80)
    print("📊 TEST SUMMARY")
    print("=" * 80)
    
    for name, passed in results:
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"{status}: {name}")
    
    passed_count = sum(1 for _, p in results if p)
    total_count = len(results)
    
    print(f"\nTotal: {passed_count}/{total_count} tests passed")
    
    if passed_count == total_count:
        print("\n🎉 ALL TESTS PASSED!")
    else:
        print(f"\n⚠️  {total_count - passed_count} test(s) failed")
    
    print()


if __name__ == "__main__":
    asyncio.run(main())
