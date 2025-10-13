"""Sync router for stock data synchronization."""
from datetime import date, timedelta
from typing import Optional
import asyncio
import logging

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db

logger = logging.getLogger(__name__)
from app.services.sync_service import (
    sync_symbol,
    sync_all_symbols,
    get_missing_dates
)
from app.services.telegram_notifier import get_telegram_notifier

router = APIRouter(prefix="/v1/sync", tags=["sync"])


async def run_batch_sync_background():
    """
    Background task to run daily batch sync and send notifications.
    """
    telegram = get_telegram_notifier()
    
    try:
        # Calculate date range: past 90 days (optimized for vnstock API compatibility)
        # Note: vnstock API may fail with ranges > 90 days for some symbols
        to_date = date.today()
        from_date = to_date - timedelta(days=90)
        
        # Send start notification
        if telegram:
            await telegram.send_message(
                f"🚀 *Daily Batch Sync Started*\n\n"
                f"📅 Date Range: {from_date} → {to_date}\n"
                f"⚡ Mode: Parallel (3 workers)\n"
                f"⏰ Started at: {date.today().isoformat()}\n\n"
                f"_Sync will complete in background..._"
            )
        
        # Call sync_all_symbols with optimized settings for daily batch
        sync_result = await sync_all_symbols(
            from_date=from_date,
            to_date=to_date,
            parallel=True,
            max_workers=3
        )
        
        results = sync_result["results"]
        metrics = sync_result["metrics"]
        
        response_data = {
            "status": "completed",
            "summary": {
                "total_symbols": metrics["total_symbols"],
                "success": metrics["success_count"],
                "errors": metrics["error_count"],
                "no_data": metrics["no_data_count"],
                "up_to_date": metrics["up_to_date_count"],
                "skipped_old": metrics["skipped_old_count"],
                "total_records_inserted": metrics["total_inserted"],
                "success_rate": f"{metrics['success_rate']}%",
                "error_rate": f"{metrics['error_rate']}%",
                "avg_records_per_symbol": round(metrics["avg_records_per_symbol"], 1),
                "date_range": {
                    "from": from_date.isoformat(),
                    "to": to_date.isoformat(),
                    "days": 90
                },
                "optimization": {
                    "parallel": True,
                    "max_workers": 3,
                    "note": "Daily batch optimized for cron jobs"
                }
            }
        }
        
        # Send success notification to Telegram
        if telegram:
            await telegram.send_sync_success_notification(response_data["summary"])
        
    except Exception as e:
        error_message = str(e)
        
        # Send error notification to Telegram
        if telegram:
            await telegram.send_sync_error_notification(error_message)


class SyncRequest(BaseModel):
    """Request model for sync operations."""
    from_date: Optional[str] = Field(None, description="Start date in YYYY-MM-DD format")
    to_date: Optional[str] = Field(None, description="End date in YYYY-MM-DD format")


class SyncAllRequest(BaseModel):
    """Request model for syncing all symbols."""
    from_date: Optional[str] = Field(None, description="Start date in YYYY-MM-DD format")
    to_date: Optional[str] = Field(None, description="End date in YYYY-MM-DD format")
    parallel: bool = Field(False, description="Whether to run in parallel")


@router.post("/symbol/{symbol}")
async def sync_single_symbol(
    symbol: str,
    request: SyncRequest = SyncRequest(),
    db: AsyncSession = Depends(get_db)
):
    """
    Synchronize data for a single symbol.
    
    Args:
        symbol: Stock symbol to sync
        request: Optional date range
        db: Database session
        
    Returns:
        Sync result dictionary
    """
    try:
        # Parse dates
        from_date = date.fromisoformat(request.from_date) if request.from_date else None
        to_date = date.fromisoformat(request.to_date) if request.to_date else None
        
        # Pass session to sync_symbol
        result = await sync_symbol(symbol.upper(), from_date, to_date, session=db)
        return result
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"Invalid date format: {e}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/all")
async def sync_all(
    request: SyncAllRequest = SyncAllRequest()
):
    """
    Synchronize data for all active symbols.
    
    OPTIMIZED: No longer requires db session parameter.
    Each worker creates its own session to avoid connection conflicts.
    
    Args:
        request: Sync configuration
        
    Returns:
        List of sync results
    """
    try:
        # Parse dates
        from_date = date.fromisoformat(request.from_date) if request.from_date else None
        to_date = date.fromisoformat(request.to_date) if request.to_date else None
        
        # Call optimized sync function (creates own sessions)
        results = await sync_all_symbols(
            from_date,
            to_date,
            parallel=request.parallel
        )
        
        return {
            "total": len(results),
            "results": results
        }
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"Invalid date format: {e}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/missing/{symbol}")
async def get_missing(
    symbol: str,
    from_date: Optional[str] = None,
    to_date: Optional[str] = None,
    db: AsyncSession = Depends(get_db)
):
    """
    Get missing dates for a symbol without fetching data.
    
    Args:
        symbol: Stock symbol
        from_date: Optional start date (YYYY-MM-DD)
        to_date: Optional end date (YYYY-MM-DD)
        db: Database session
        
    Returns:
        Missing dates information
    """
    try:
        # Parse dates
        from_dt = date.fromisoformat(from_date) if from_date else None
        to_dt = date.fromisoformat(to_date) if to_date else None
        
        result = await get_missing_dates(db, symbol.upper(), from_dt, to_dt)
        return result
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"Invalid date format: {e}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/batch-daily")
async def sync_batch_daily():
    """
    🚀 DAILY BATCH SYNC: Start background sync for the past 90 days.
    
    Optimized for daily cron jobs with timeout protection.
    
    This endpoint:
    - Returns immediately with 200 status (avoids timeout)
    - Starts sync in background task
    - Sends Telegram notifications for start/completion/failure
    - Perfect for cron jobs with 30s timeout limits
    
    Returns:
        Immediate confirmation that background sync was started
        
    Background process will:
    - Sync data for the past 90 days (optimized for vnstock API)
    - Run in parallel with 3 workers
    - Send completion notifications via Telegram
    """
    try:
        # Start background sync task
        asyncio.create_task(run_batch_sync_background())
        
        return {
            "status": "accepted",
            "message": "Daily batch sync started in background",
            "timestamp": date.today().isoformat(),
            "note": "Check Telegram for completion notifications"
        }
        
    except Exception as e:
        raise HTTPException(
            status_code=500, 
            detail=f"Failed to start background sync: {str(e)}"
        )



async def run_batch_today_background():
    """
    Context-aware background sync for today's data.
    
    Architecture Principles:
    1. Single Responsibility: Route to correct sync method
    2. Tách logic khỏi I/O: Delegates to helpers
    3. Config-driven: Time-based, database config
    4. Stateless: No session state
    5. Reproducible: Same time = same behavior
    6. Logging: Telegram + structured logs
    """
    from datetime import datetime
    from app.services.sync_helpers import (
        sync_intraday_realtime_prices,
        sync_eod_batch_all_symbols,
        is_market_hours
    )
    
    telegram = get_telegram_notifier()
    
    try:
        # Determine mode
        trading_hours = is_market_hours()
        mode = "INTRADAY" if trading_hours else "EOD"
        today = date.today()
        now = datetime.now()
        
        logger.info(f"🚀 batch-today: mode={mode}, time={now.strftime('%H:%M:%S')}")
        
        # INTRADAY MODE
        if trading_hours:
            if telegram:
                await telegram.send_message(
                    f"📊 *Intraday Realtime Update*\n\n"
                    f"🕐 Time: {now.strftime('%H:%M:%S')}\n"
                    f"📈 Market: OPEN\n"
                    f"_Updating live prices..._"
                )
            
            metrics = await sync_intraday_realtime_prices(telegram)
            
            if telegram:
                await telegram.send_message(
                    f"✅ *Realtime Complete*\n\n"
                    f"  • Updated: {metrics['success']}/{metrics['total']}\n"
                    f"  • Errors: {metrics['errors']}\n"
                    f"  • Time: {metrics['time']}"
                )
        
        # EOD MODE
        else:
            if telegram:
                await telegram.send_message(
                    f"📅 *EOD Sync Started*\n\n"
                    f"📆 Date: {today}\n"
                    f"🕐 Time: {now.strftime('%H:%M:%S')}\n"
                    f"_Syncing EOD data..._"
                )
            
            metrics = await sync_eod_batch_all_symbols(telegram)
            
            if telegram:
                await telegram.send_message(
                    f"✅ *EOD Complete*\n\n"
                    f"  • Success: {metrics['success']}/{metrics['total']}\n"
                    f"  • Records: {metrics['records']}\n"
                    f"  • Rate: {metrics['success_rate']}%"
                )
        
    except Exception as e:
        logger.error(f"❌ batch-today failed: {e}", exc_info=True)
        if telegram:
            await telegram.send_message(
                f"❌ *Sync Failed*\n\nError: {str(e)}"
            )



@router.get("/batch-today")
async def sync_batch_today():
    """
    📅 SMART BATCH SYNC: Context-aware sync for today's data.
    
    **Intelligent Behavior:**
    
    🕐 **During Trading Hours (9:00-15:00):**
    - Syncs REALTIME prices for priority symbols only
    - Uses `stock_data_detail_config` table for symbol list
    - Fast updates (intraday/realtime API)
    - Perfect for monitoring active positions
    
    📊 **After Market Close (>15:00):**
    - Full EOD batch sync for ALL symbols
    - Uses `stock_config` table for complete list
    - Historical OHLCV data with volume
    - Ready for indicators calculation
    
    **Database Tables Used:**
    - `stock_data_detail_config`: Priority symbols (intraday mode)
    - `stock_config`: All symbols (EOD mode)
    - `stock_data`: OHLCV storage
    - `stock_realtime_price`: Live prices (trading hours)
    
    **Optimized for:**
    - ✅ Real-time tracking during market hours
    - ✅ Complete EOD data after close
    - ✅ Minimal API calls (context-aware)
    - ✅ PostgreSQL 1GB RAM friendly
    
    **Returns:**
    - Immediate 200 response (background task)
    - Telegram notifications on completion
    - Different messages for intraday vs EOD mode
    
    **Recommended Schedule:**
    ```bash
    # Intraday updates every 5 minutes (9:00-15:00)
    */5 9-14 * * 1-5 curl http://localhost:8000/v1/sync/batch-today
    
    # EOD sync after market close (15:30)
    30 15 * * 1-5 curl http://localhost:8000/v1/sync/batch-today
    ```
    
    **Architecture:**
    - Context-aware: Behavior changes based on time
    - Stateless: No session state
    - Config-driven: Different symbol lists per mode
    - Optimized: Minimal load on 1GB PostgreSQL
    """
    from datetime import datetime, time as dt_time
    
    try:
        # Determine mode based on current time
        now = datetime.now()
        current_time = now.time()
        market_open = dt_time(9, 0)
        market_close = dt_time(15, 0)
        
        is_trading_hours = market_open <= current_time <= market_close
        mode = "INTRADAY" if is_trading_hours else "EOD"
        
        # Start background sync task
        asyncio.create_task(run_batch_today_background())
        
        return {
            "status": "accepted",
            "message": f"Smart sync started in background ({mode} mode)",
            "date": date.today().isoformat(),
            "time": now.strftime("%H:%M:%S"),
            "mode": mode,
            "scope": "Priority symbols (realtime)" if is_trading_hours else "All symbols (EOD)",
            "timestamp": now.isoformat(),
            "note": "Check Telegram for completion notifications"
        }
        
    except Exception as e:
        raise HTTPException(
            status_code=500, 
            detail=f"Failed to start smart sync: {str(e)}"
        )


@router.post("/test-telegram")
async def test_telegram_notification():
    """
    🧪 Test Telegram notification configuration.
    
    Sends a test message to verify Telegram bot setup.
    
    Returns:
        Test result
    """
    telegram = get_telegram_notifier()
    
    if not telegram:
        raise HTTPException(
            status_code=500, 
            detail="Telegram notifications not configured. Check TELEGRAM_BOT_TOKEN and TELEGRAM_GROUP_CHAT_ID in environment variables."
        )
    
    try:
        success = await telegram.send_test_notification()
        
        if success:
            return {
                "status": "success",
                "message": "Test notification sent to Telegram successfully",
                "chat_id": telegram.chat_id
            }
        else:
            raise HTTPException(
                status_code=500,
                detail="Failed to send test notification. Check bot token and chat ID configuration."
            )
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Telegram test failed: {str(e)}")
