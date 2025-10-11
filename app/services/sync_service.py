"""Service for synchronizing stock data."""
import logging
from datetime import date, timedelta
from typing import List, Dict, Any, Optional, Set

from sqlalchemy.ext.asyncio import AsyncSession

from app.settings import settings
from app.crud import get_active_symbols, get_existing_dates, bulk_upsert_stock_data
from app.services.vnstock_client import fetch_ohlcv
from app.services.trading_calendar import get_missing_trading_days, generate_trading_days
from app.db import async_session_maker

logger = logging.getLogger(__name__)


async def sync_symbol(
    symbol: str,
    from_date: Optional[date] = None,
    to_date: Optional[date] = None,
    session: Optional[AsyncSession] = None
) -> Dict[str, Any]:
    """
    Synchronize data for a single symbol.
    
    OPTIMIZED: Uses own session to avoid 'prepared' state errors in parallel execution.
    
    Args:
        symbol: Stock symbol
        from_date: Optional start date (defaults to DEFAULT_YEARS ago)
        to_date: Optional end date (defaults to today)
        session: Optional existing session (creates new if None)
        
    Returns:
        Dictionary with sync results
    """
    # Set default dates
    if to_date is None:
        to_date = date.today()
    if from_date is None:
        from_date = to_date - timedelta(days=settings.DEFAULT_YEARS * 365)
    
    logger.info(f"Syncing {symbol} from {from_date} to {to_date}")
    
    # Use provided session or create new one (important for parallel execution)
    should_close = False
    if session is None:
        session = async_session_maker()
        should_close = True
    
    try:
        # Get existing dates
        existing_dates = await get_existing_dates(session, symbol, from_date, to_date)
        
        # Calculate missing TRADING days (excludes weekends + holidays)
        # OPTIMIZATION: Use earliest existing date as min_date to avoid counting pre-IPO dates
        min_date = min(existing_dates) if existing_dates else None
        all_missing_dates = get_missing_trading_days(from_date, to_date, existing_dates, min_date=min_date)
        
        # FILTER: Ignore recent dates that might not have data yet (vnstock delay)
        # Ignore dates in current month and last month as data might be delayed
        today = date.today()
        current_month_start = today.replace(day=1)
        last_month_end = current_month_start - timedelta(days=1)
        last_month_start = last_month_end.replace(day=1)
        
        ignore_start = last_month_start
        missing_dates = {d for d in all_missing_dates if d < ignore_start}
        
        # ADDITIONAL FILTER: Ignore very old dates that are persistently missing
        # If a date is > 2 years old and still missing, likely data doesn't exist
        two_years_ago = today - timedelta(days=730)
        persistently_missing = {d for d in missing_dates if d < two_years_ago}
        if persistently_missing:
            missing_dates = missing_dates - persistently_missing
            logger.info(f"🗂️ {symbol}: Ignored {len(persistently_missing)} very old missing dates (>2 years)")
        
        if len(all_missing_dates) != len(missing_dates):
            ignored_count = len(all_missing_dates) - len(missing_dates)
            ignored_dates = sorted([d for d in all_missing_dates if d >= ignore_start or d < two_years_ago])
            logger.info(f"⏰ {symbol}: Ignored {ignored_count} dates (recent/old): {[d.isoformat() for d in ignored_dates[:5]]}...")
        
        if not missing_dates:
            logger.info(f"✅ {symbol}: Up to date")
            return {
                "symbol": symbol,
                "status": "up_to_date",
                "missing_count": 0,
                "inserted": 0,
                "updated": 0
            }
        
        # EARLY EXIT OPTIMIZATION: Skip if very few old missing dates
        # If <= 20 missing dates AND all are older than 1 month, skip to save resources
        one_month_ago = date.today() - timedelta(days=30)
        old_missing_dates = {d for d in missing_dates if d <= one_month_ago}
        
        if len(missing_dates) <= 20 and len(old_missing_dates) == len(missing_dates):
            logger.info(f"⏭️ {symbol}: Skipping {len(missing_dates)} old missing dates (all >1 month old)")
            return {
                "symbol": symbol,
                "status": "skipped_old_data",
                "missing_count": len(missing_dates),
                "inserted": 0,
                "updated": 0
            }
        
        # OPTIMIZATION: If many missing dates (>100) OR long time range (>2 years), fetch in larger chunks
        years_back = (to_date - from_date).days // 365
        chunk_days = settings.CHUNK_DAYS
        
        if len(missing_dates) > 100 or years_back > 2:
            chunk_days = 3 * 365  # Fetch 3 years at once for large ranges
            logger.info(f"🔄 {symbol}: Using large chunks ({chunk_days} days) due to {len(missing_dates)} missing dates or {years_back} years back")
        
        # Fetch data from vnstock
        records = await fetch_ohlcv(symbol, from_date, to_date, chunk_days=chunk_days)
        
        if not records:
            logger.warning(f"⚠️ {symbol}: No data returned from vnstock")
            return {
                "symbol": symbol,
                "status": "no_data",
                "missing_count": len(missing_dates),
                "inserted": 0,
                "updated": 0
            }
        
        # Filter to only missing dates
        filtered_records = []
        for record in records:
            date_str = record.get('date')
            if isinstance(date_str, str):
                trade_date = date.fromisoformat(date_str)
            else:
                trade_date = date_str
            
            if trade_date in missing_dates:
                filtered_records.append(record)
        
        if not filtered_records:
            logger.info(f"✅ {symbol}: All fetched data already exists")
            return {
                "symbol": symbol,
                "status": "up_to_date",
                "missing_count": 0,
                "inserted": 0,
                "updated": 0
            }
        
        # Bulk upsert
        rows_affected = await bulk_upsert_stock_data(session, filtered_records)
        
        logger.info(f"✅ {symbol}: Inserted {rows_affected} records")
        
        return {
            "symbol": symbol,
            "status": "success",
            "missing_count": len(missing_dates),
            "inserted": rows_affected,
            "updated": 0
        }
        
    except Exception as e:
        logger.error(f"❌ {symbol}: Error - {e}", exc_info=True)
        return {
            "symbol": symbol,
            "status": "error",
            "error": str(e),
            "missing_count": 0,
            "inserted": 0,
            "updated": 0
        }
    finally:
        if should_close:
            await session.close()


async def sync_all_symbols(
    from_date: Optional[date] = None,
    to_date: Optional[date] = None,
    parallel: bool = False,
    max_workers: Optional[int] = None
) -> Dict[str, Any]:
    """
    Synchronize data for all active symbols.
    
    OPTIMIZED FOR FREE TIER:
    - Each worker gets own session (prevents 'prepared' state errors)
    - Configurable concurrency limit
    - Sequential fallback for resource-constrained environments
    
    Args:
        from_date: Optional start date
        to_date: Optional end date
        parallel: Whether to run in parallel (default: False for free tier)
        max_workers: Max parallel workers (default: from settings, recommended 2-3 for free tier)
        
    Returns:
        Dictionary with sync results and metrics
    """
    # Get active symbols (use temporary session)
    async with async_session_maker() as temp_session:
        symbols = await get_active_symbols(temp_session)
    
    if not symbols:
        logger.warning("No active symbols found")
        return {
            "results": [],
            "metrics": {
                "total_symbols": 0,
                "success_count": 0,
                "error_count": 0,
                "no_data_count": 0,
                "up_to_date_count": 0,
                "total_inserted": 0,
                "success_rate": 0.0,
                "error_rate": 0.0,
                "avg_records_per_symbol": 0.0
            }
        }
    
    logger.info(f"🚀 Starting sync for {len(symbols)} symbols")
    
    # Determine max workers (default lower for free tier)
    if max_workers is None:
        max_workers = min(settings.MAX_WORKERS, 3)  # Cap at 3 for free tier
    
    results = []
    
    if parallel and len(symbols) > 1:
        import asyncio
        
        # CRITICAL: Limit concurrency to avoid connection pool exhaustion
        # Free tier: 1 CPU → max 2-3 concurrent tasks recommended
        semaphore = asyncio.Semaphore(max_workers)
        
        async def sync_with_semaphore(sym: str):
            async with semaphore:
                # Each worker creates its own session
                return await sync_symbol(sym, from_date, to_date, session=None)
        
        logger.info(f"⚡ Running in parallel with {max_workers} workers")
        
        # Run in parallel
        tasks = [sync_with_semaphore(sym) for sym in symbols]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Handle exceptions
        results = [
            r if not isinstance(r, Exception) else {
                "symbol": symbols[i],
                "status": "error",
                "error": str(r),
                "missing_count": 0,
                "inserted": 0,
                "updated": 0
            }
            for i, r in enumerate(results)
        ]
    else:
        # Sequential execution (RECOMMENDED for free tier)
        logger.info(f"🐌 Running sequentially (safer for free tier)")
        for symbol in symbols:
            result = await sync_symbol(symbol, from_date, to_date, session=None)
            results.append(result)
    
    # Calculate metrics
    success_count = sum(1 for r in results if r.get('status') == 'success')
    error_count = sum(1 for r in results if r.get('status') == 'error')
    no_data_count = sum(1 for r in results if r.get('status') == 'no_data')
    up_to_date_count = sum(1 for r in results if r.get('status') == 'up_to_date')
    skipped_old_count = sum(1 for r in results if r.get('status') == 'skipped_old_data')
    total_inserted = sum(r.get('inserted', 0) for r in results)
    
    total_symbols = len(symbols)
    success_rate = (success_count / total_symbols * 100) if total_symbols > 0 else 0.0
    error_rate = (error_count / total_symbols * 100) if total_symbols > 0 else 0.0
    avg_records_per_symbol = total_inserted / total_symbols if total_symbols > 0 else 0.0
    
    metrics = {
        "total_symbols": total_symbols,
        "success_count": success_count,
        "error_count": error_count,
        "no_data_count": no_data_count,
        "up_to_date_count": up_to_date_count,
        "skipped_old_count": skipped_old_count,
        "total_inserted": total_inserted,
        "success_rate": round(success_rate, 2),
        "error_rate": round(error_rate, 2),
        "avg_records_per_symbol": round(avg_records_per_symbol, 2)
    }
    
    # Summary logging
    logger.info(f"✅ Sync completed: {success_count} success, {error_count} errors, {total_inserted} records inserted")
    logger.info(f"📊 Success rate: {metrics['success_rate']}%, Error rate: {metrics['error_rate']}%")
    
    return {
        "results": results,
        "metrics": metrics
    }


async def get_missing_dates(
    session: AsyncSession,
    symbol: str,
    from_date: Optional[date] = None,
    to_date: Optional[date] = None
) -> Dict[str, Any]:
    """
    Get missing TRADING dates for a symbol without fetching data.
    
    Now correctly excludes weekends and Vietnam public holidays.
    
    Args:
        session: Database session
        symbol: Stock symbol
        from_date: Optional start date
        to_date: Optional end date
        
    Returns:
        Dictionary with missing dates info
    """
    # Set default dates
    if to_date is None:
        to_date = date.today()
    if from_date is None:
        from_date = to_date - timedelta(days=settings.DEFAULT_YEARS * 365)
    
    # Get existing dates
    existing_dates = await get_existing_dates(session, symbol, from_date, to_date)
    
    # Calculate missing TRADING days (excludes weekends + holidays)
    all_trading_days = generate_trading_days(from_date, to_date)
    missing_dates = sorted(all_trading_days - existing_dates)
    
    return {
        "symbol": symbol,
        "from_date": from_date.isoformat(),
        "to_date": to_date.isoformat(),
        "total_trading_days": len(all_trading_days),
        "existing_count": len(existing_dates),
        "missing_count": len(missing_dates),
        "missing_dates": [d.isoformat() for d in missing_dates[:100]],  # Limit to 100
        "note": "Trading days exclude weekends and Vietnam public holidays"
    }
