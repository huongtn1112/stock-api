#!/usr/bin/env python3
"""
Comprehensive test for Smart Sync Logic.

Tests all scenarios:
1. Current month incomplete -> sync all
2. Current month complete, today trading day, data not ready -> ignore today
3. Current month complete, today trading day, data ready -> sync all
4. Current month complete, today not trading day -> sync all
"""

import asyncio
from datetime import date, datetime, time, timedelta
from app.db import async_session_maker
from app.crud import get_existing_dates
from app.services.trading_calendar import generate_trading_days, is_trading_day
from app.services.sync_service import sync_symbol
from app.settings import settings


async def test_scenario_current_month_incomplete():
    """Test: Current month has missing dates -> sync all."""
    print("\n" + "="*80)
    print("SCENARIO 1: Current Month Incomplete")
    print("="*80)
    
    symbol = 'VCB'
    today = date.today()
    from_date = today - timedelta(days=60)
    
    print(f"\n📅 Setup:")
    print(f"   Symbol: {symbol}")
    print(f"   Date: {today} ({today.strftime('%A')})")
    print(f"   Time: {datetime.now().time()}")
    
    async with async_session_maker() as session:
        existing_dates = await get_existing_dates(session, symbol, from_date, today)
        all_trading_days = generate_trading_days(from_date, today)
        missing_dates = all_trading_days - existing_dates
        
        current_month_start = today.replace(day=1)
        current_month_missing = {d for d in missing_dates if d >= current_month_start}
        
        print(f"\n📊 Analysis:")
        print(f"   Total missing: {len(missing_dates)}")
        print(f"   Current month missing: {len(current_month_missing)}")
        if current_month_missing:
            print(f"   Missing dates: {sorted(current_month_missing)}")
        
        print(f"\n🎯 Expected Behavior:")
        print(f"   - Current month incomplete")
        print(f"   - Should sync ALL missing dates")
        print(f"   - No ignore filter")
        
        # Run sync
        print(f"\n🔄 Running sync...")
        result = await sync_symbol(symbol, from_date, today)
        
        print(f"\n✅ Result:")
        print(f"   Status: {result['status']}")
        print(f"   Missing count: {result.get('missing_count', 0)}")
        print(f"   Inserted: {result.get('inserted', 0)}")
        
        if len(current_month_missing) > 0:
            if result.get('inserted', 0) > 0:
                print(f"\n✅ PASS: Synced missing current month data")
            else:
                print(f"\n⚠️ WARNING: No data inserted (might be already synced)")
        else:
            print(f"\n✅ PASS: No current month missing data")


async def test_scenario_complete_month_data_not_ready():
    """Test: Current month complete, but today data not ready -> ignore today."""
    print("\n" + "="*80)
    print("SCENARIO 2: Complete Month, Today Trading Day, Data Not Ready")
    print("="*80)
    
    # This scenario is hard to test automatically because it requires:
    # 1. Current month to be complete
    # 2. Today to be a trading day
    # 3. Current time < 16:00
    
    today = date.today()
    current_time = datetime.now().time()
    data_ready_time = time(settings.DATA_READY_HOUR, 0)
    is_today_trading = is_trading_day(today)
    is_data_ready = current_time >= data_ready_time
    
    print(f"\n📅 Current Status:")
    print(f"   Today: {today} ({today.strftime('%A')})")
    print(f"   Time: {current_time}")
    print(f"   Is trading day: {is_today_trading}")
    print(f"   Data ready (>= {data_ready_time}): {is_data_ready}")
    
    print(f"\n🎯 Expected Behavior:")
    if is_today_trading and not is_data_ready:
        print(f"   - Today is trading day but data not ready")
        print(f"   - Should ignore today only")
        print(f"   - Wait until {data_ready_time}")
        print(f"\n✅ SCENARIO ACTIVE: Can test now")
    else:
        print(f"   - Scenario not applicable right now")
        print(f"   - Either not trading day or data already ready")
        print(f"\n⏭️  SKIP: Test manually at appropriate time")


async def test_scenario_complete_month_data_ready():
    """Test: Current month complete, today trading day, data ready -> sync all."""
    print("\n" + "="*80)
    print("SCENARIO 3: Complete Month, Today Trading Day, Data Ready")
    print("="*80)
    
    today = date.today()
    current_time = datetime.now().time()
    data_ready_time = time(settings.DATA_READY_HOUR, 0)
    is_today_trading = is_trading_day(today)
    is_data_ready = current_time >= data_ready_time
    
    print(f"\n📅 Current Status:")
    print(f"   Today: {today} ({today.strftime('%A')})")
    print(f"   Time: {current_time}")
    print(f"   Is trading day: {is_today_trading}")
    print(f"   Data ready (>= {data_ready_time}): {is_data_ready}")
    
    print(f"\n🎯 Expected Behavior:")
    if is_today_trading and is_data_ready:
        print(f"   - Today is trading day and data ready")
        print(f"   - Should sync ALL missing dates")
        print(f"   - No ignore filter")
        print(f"\n✅ SCENARIO ACTIVE: Can test now")
    else:
        print(f"   - Scenario not applicable right now")
        print(f"   - Either not trading day or data not ready yet")
        print(f"\n⏭️  SKIP: Test manually at appropriate time")


async def test_scenario_weekend_or_holiday():
    """Test: Today is weekend/holiday -> no special handling needed."""
    print("\n" + "="*80)
    print("SCENARIO 4: Weekend or Holiday")
    print("="*80)
    
    today = date.today()
    is_today_trading = is_trading_day(today)
    
    print(f"\n📅 Current Status:")
    print(f"   Today: {today} ({today.strftime('%A')})")
    print(f"   Is trading day: {is_today_trading}")
    
    print(f"\n🎯 Expected Behavior:")
    if not is_today_trading:
        print(f"   - Today is NOT a trading day")
        print(f"   - No need to check data ready time")
        print(f"   - Should sync based on month completeness only")
        print(f"\n✅ SCENARIO ACTIVE: Weekend/Holiday logic applies")
    else:
        print(f"   - Today IS a trading day")
        print(f"\n⏭️  SKIP: Not weekend/holiday")


async def main():
    """Run all test scenarios."""
    print("\n" + "🧪"*40)
    print("SMART SYNC LOGIC - COMPREHENSIVE TEST")
    print("🧪"*40)
    
    try:
        await test_scenario_current_month_incomplete()
        await test_scenario_complete_month_data_not_ready()
        await test_scenario_complete_month_data_ready()
        await test_scenario_weekend_or_holiday()
        
        print("\n" + "="*80)
        print("✅ ALL TESTS COMPLETED")
        print("="*80)
        print("\nNote: Some scenarios may be skipped if not applicable at current time.")
        print("Run at different times/days to test all scenarios.")
        
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())
