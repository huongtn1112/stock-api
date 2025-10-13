"""
Clean sync helper functions following principles.

Principles:
1. Single Responsibility
2. Tách logic khỏi I/O
3. Config-driven
4. Stateless
5. Reproducible
"""

import logging
from datetime import date, datetime, time as dt_time
from typing import Dict, Any

logger = logging.getLogger(__name__)


async def sync_intraday_realtime_prices(telegram_notifier) -> Dict[str, Any]:
    """
    Sync realtime prices for priority symbols during trading hours.
    
    Principles:
    - Single Responsibility: Only sync intraday prices
    - Stateless: Creates own session, no side effects
    - Config-driven: Uses stock_data_detail_config table
    - Reproducible: Same symbols = same result
    
    Returns:
        Dict with metrics: {success, errors, total, symbols, time}
    """
    from app.crud import get_realtime_symbols, upsert_realtime_price
    from app.services.vnstock_intraday_client import fetch_realtime_price
    from app.db import async_session_maker
    
    now = datetime.now()
    success_count = 0
    error_count = 0
    symbols_processed = []
    
    try:
        # Create own session (avoid connection conflicts)
        async with async_session_maker() as session:
            # Get priority symbols from config
            priority_symbols = await get_realtime_symbols(session)
            
            if not priority_symbols:
                logger.warning("No priority symbols in stock_data_detail_config")
                return {
                    "success": 0,
                    "errors": 0,
                    "total": 0,
                    "symbols": [],
                    "time": now.strftime('%H:%M:%S')
                }
            
            logger.info(f"Starting intraday sync for {len(priority_symbols)} symbols")
            
            # Process each symbol
            for symbol_obj in priority_symbols:
                symbol = symbol_obj.symbol
                try:
                    # Fetch from vnstock
                    price_data = await fetch_realtime_price(symbol)
                    
                    if price_data:
                        # Upsert to database
                        await upsert_realtime_price(session, symbol, price_data)
                        success_count += 1
                        symbols_processed.append(symbol)
                        logger.info(
                            f"✅ {symbol}: {price_data.get('last_price')} "
                            f"({price_data.get('change_percent', 0):+.2f}%)"
                        )
                    else:
                        error_count += 1
                        logger.warning(f"⚠️ No data for {symbol}")
                        
                except Exception as e:
                    error_count += 1
                    logger.error(f"❌ Failed {symbol}: {e}")
            
            # Commit all changes
            await session.commit()
            logger.info(f"Intraday sync complete: {success_count} success, {error_count} errors")
    
    except Exception as e:
        logger.error(f"❌ Intraday sync failed: {e}", exc_info=True)
        raise
    
    return {
        "success": success_count,
        "errors": error_count,
        "total": len(priority_symbols),
        "symbols": symbols_processed,
        "time": now.strftime('%H:%M:%S')
    }


async def sync_eod_batch_all_symbols(telegram_notifier) -> Dict[str, Any]:
    """
    Sync EOD data for all active symbols after market close.
    
    Principles:
    - Single Responsibility: Only sync EOD data
    - Stateless: No session state
    - Config-driven: Uses stock_config table
    - Reproducible: Same date = same result
    
    Returns:
        Dict with metrics: {success, errors, total, records, success_rate, date, time}
    """
    from app.services.sync_service import sync_all_symbols
    
    today = date.today()
    now = datetime.now()
    
    try:
        logger.info(f"Starting EOD sync for {today}")
        
        # Call existing sync service (handles own sessions)
        sync_result = await sync_all_symbols(
            from_date=today,
            to_date=today,
            parallel=True,
            max_workers=3  # Optimized for 1GB RAM PostgreSQL
        )
        
        metrics = sync_result["metrics"]
        
        logger.info(
            f"EOD sync complete: {metrics['success_count']}/{metrics['total_symbols']} symbols, "
            f"{metrics['total_inserted']} records"
        )
        
        return {
            "success": metrics["success_count"],
            "errors": metrics["error_count"],
            "total": metrics["total_symbols"],
            "records": metrics["total_inserted"],
            "success_rate": metrics["success_rate"],
            "date": today.isoformat(),
            "time": now.strftime('%H:%M:%S')
        }
        
    except Exception as e:
        logger.error(f"❌ EOD sync failed: {e}", exc_info=True)
        raise


def is_market_hours() -> bool:
    """
    Check if current time is within trading hours.
    
    Principles:
    - Stateless: Pure function based on current time
    - Reproducible: Same time = same result
    - Single Responsibility: Only time check
    
    Trading hours: 9:00 AM - 3:00 PM (Vietnam time)
    
    Returns:
        True if within trading hours, False otherwise
    """
    now = datetime.now()
    current_time = now.time()
    market_open = dt_time(9, 0)
    market_close = dt_time(15, 0)
    
    return market_open <= current_time <= market_close
