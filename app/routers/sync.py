"""Sync router for stock data synchronization."""
from datetime import date, timedelta
from typing import Optional
import asyncio

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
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
