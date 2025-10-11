"""Admin router for advanced operations."""
from datetime import date, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, BackgroundTasks
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.settings import settings
from app.services.sync_service import sync_all_symbols

router = APIRouter(prefix="/admin", tags=["admin"])


class SyncAllMissingRequest(BaseModel):
    """Request model for syncing all missing data."""
    years_back: Optional[int] = Field(None, description="Number of years to look back (default: from settings)")
    parallel: bool = Field(True, description="Run in parallel mode")
    max_workers: Optional[int] = Field(None, description="Override MAX_WORKERS setting")


class BackfillRequest(BaseModel):
    """Request for backfilling historical data."""
    from_date: Optional[str] = Field(None, description="Start date (YYYY-MM-DD)")
    to_date: Optional[str] = Field(None, description="End date (YYYY-MM-DD)")
    symbols: Optional[list[str]] = Field(None, description="Specific symbols to backfill (default: all active)")
    parallel: bool = Field(True, description="Run in parallel")


class ValidateSymbolsRequest(BaseModel):
    """Request model for validating symbols."""
    max_symbols: Optional[int] = Field(None, description="Limit number of symbols to validate")
    days_back: int = Field(30, description="Days to look back for validation")
    dry_run: bool = Field(True, description="Only validate, don't update database")


@router.post("/sync-all-missing")
async def sync_all_missing_data(
    request: SyncAllMissingRequest = SyncAllMissingRequest()
):
    """
    🎯 ENDPOINT CHÍNH: Đồng bộ TẤT CẢ dữ liệu còn thiếu cho tất cả mã active.
    
    OPTIMIZED FOR FREE TIER:
    - No longer requires db session (creates own sessions)
    - Each worker gets isolated session
    - Prevents 'prepared' state errors
    
    Endpoint này sẽ:
    1. Lấy tất cả mã có is_active=true từ stock_config
    2. Với mỗi mã, kiểm tra dữ liệu còn thiếu trong khoảng thời gian
    3. Tự động fetch và upsert dữ liệu thiếu
    4. Trả về báo cáo chi tiết
    
    Args:
        request: Cấu hình sync
        
    Returns:
        Báo cáo tổng hợp kết quả sync
    """
    # Tính toán khoảng thời gian
    to_date = date.today()
    years_back = request.years_back or settings.DEFAULT_YEARS
    from_date = to_date - timedelta(days=years_back * 365)
    
    # Determine max workers (cap at 3 for free tier)
    max_workers = request.max_workers or min(settings.MAX_WORKERS, 3)
    
    # Gọi optimized sync_all_symbols
    sync_result = await sync_all_symbols(
        from_date=from_date,
        to_date=to_date,
        parallel=request.parallel,
        max_workers=max_workers
    )
    
    results = sync_result["results"]
    metrics = sync_result["metrics"]
    
    return {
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
            "avg_records_per_symbol": metrics["avg_records_per_symbol"],
            "date_range": {
                "from": from_date.isoformat(),
                "to": to_date.isoformat(),
                "years": years_back
            },
            "optimization": {
                "parallel": request.parallel,
                "max_workers": max_workers,
                "note": "Free tier optimized: 3 max workers, isolated sessions"
            }
        },
        "details": results
    }


@router.post("/backfill")
async def backfill_historical_data(
    request: BackfillRequest,
    background_tasks: BackgroundTasks
):
    """
    Backfill historical data for specific symbols or all active symbols.
    
    OPTIMIZED: No session parameter, creates own sessions per worker.
    
    This is useful for:
    - Initial data load
    - Filling large gaps
    - Re-syncing after data issues
    
    Args:
        request: Backfill configuration
        background_tasks: FastAPI background tasks
        
    Returns:
        Task started confirmation
    """
    from_dt = date.fromisoformat(request.from_date) if request.from_date else date.today() - timedelta(days=settings.DEFAULT_YEARS * 365)
    to_dt = date.fromisoformat(request.to_date) if request.to_date else date.today()
    
    # Backfill function
    async def run_backfill():
        if request.symbols:
            # Sync specific symbols
            from app.services.sync_service import sync_symbol
            results = []
            for symbol in request.symbols:
                result = await sync_symbol(symbol, from_dt, to_dt, session=None)
                results.append(result)
            return results
        else:
            # Sync all
            return await sync_all_symbols(from_dt, to_dt, request.parallel)
    
    # Run synchronously
    results = await run_backfill()
    
    return {
        "status": "completed",
        "date_range": {
            "from": from_dt.isoformat(),
            "to": to_dt.isoformat()
        },
        "results": results
    }


@router.post("/validate-symbols")
async def validate_symbols_endpoint(
    request: ValidateSymbolsRequest = ValidateSymbolsRequest()
):
    """
    🔍 Validate all active symbols by attempting to fetch recent data.
    
    This helps identify invalid or delisted symbols before full sync.
    Invalid symbols will be automatically disabled (unless dry_run=True).
    
    Args:
        request: Validation configuration
        
    Returns:
        Validation results and summary
    """
    from app.services.symbol_validator import validate_all_symbols
    
    result = await validate_all_symbols(
        max_symbols=request.max_symbols,
        days_back=request.days_back,
        dry_run=request.dry_run
    )
    
    return {
        "status": "completed",
        "validation_summary": {
            "total_checked": result["total_symbols"],
            "valid_count": result["valid_count"],
            "no_data_count": result["no_data_count"],
            "error_count": result["error_count"],
            "disabled_count": result.get("disabled_count", 0),
            "dry_run": result["dry_run"]
        },
        "invalid_symbols": {
            "no_data": result["no_data_symbols"],
            "errors": result["error_symbols"]
        },
        "valid_symbols": result["valid_symbols"][:10],  # Show first 10
        "note": "Run with dry_run=false to automatically disable invalid symbols"
    }


@router.get("/stats")
async def get_database_stats(db: AsyncSession = Depends(get_db)):
    """
    Get database statistics.
    
    Returns:
        - Total symbols in config
        - Active symbols count
        - Total records in stock_data
        - Date coverage per symbol
    """
    from sqlalchemy import select, func
    from app.models import StockConfig, StockData
    
    # Count symbols
    total_symbols_stmt = select(func.count(StockConfig.symbol))
    active_symbols_stmt = select(func.count(StockConfig.symbol)).where(StockConfig.is_active == True)
    
    total_symbols = (await db.execute(total_symbols_stmt)).scalar()
    active_symbols = (await db.execute(active_symbols_stmt)).scalar()
    
    # Count stock_data records
    total_records_stmt = select(func.count()).select_from(StockData)
    total_records = (await db.execute(total_records_stmt)).scalar()
    
    # Get date range per symbol (top 10 by record count)
    coverage_stmt = (
        select(
            StockData.symbol,
            func.count().label('records'),
            func.min(StockData.date).label('earliest'),
            func.max(StockData.date).label('latest')
        )
        .group_by(StockData.symbol)
        .order_by(func.count().desc())
        .limit(10)
    )
    coverage_result = await db.execute(coverage_stmt)
    coverage = [
        {
            "symbol": row.symbol,
            "records": row.records,
            "earliest": row.earliest.date().isoformat() if row.earliest else None,
            "latest": row.latest.date().isoformat() if row.latest else None
        }
        for row in coverage_result
    ]
    
    return {
        "config": {
            "total_symbols": total_symbols,
            "active_symbols": active_symbols
        },
        "stock_data": {
            "total_records": total_records
        },
        "top_symbols_by_coverage": coverage
    }


@router.get("/sync-metrics")
async def get_sync_metrics():
    """
    📊 Get recent sync metrics and performance statistics.
    
    Returns aggregated metrics from recent sync operations.
    Note: This is a simplified version. For production, consider storing metrics in database.
    """
    # For now, return placeholder. In production, you'd query from a metrics table
    return {
        "note": "Metrics tracking implemented in sync_all_symbols. Check sync results for detailed metrics.",
        "available_metrics": [
            "total_symbols",
            "success_count",
            "error_count",
            "no_data_count",
            "up_to_date_count",
            "skipped_old_count",
            "total_inserted",
            "success_rate",
            "error_rate",
            "avg_records_per_symbol"
        ],
        "recommendation": "Use /admin/sync-all-missing endpoint to see live metrics"
    }
