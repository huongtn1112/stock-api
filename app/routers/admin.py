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
    results = await sync_all_symbols(
        from_date=from_date,
        to_date=to_date,
        parallel=request.parallel,
        max_workers=max_workers
    )
    
    # Tính toán thống kê tổng hợp
    total_symbols = len(results)
    success_count = sum(1 for r in results if r.get('status') == 'success')
    error_count = sum(1 for r in results if r.get('status') == 'error')
    up_to_date_count = sum(1 for r in results if r.get('status') == 'up_to_date')
    total_inserted = sum(r.get('inserted', 0) for r in results)
    
    return {
        "status": "completed",
        "summary": {
            "total_symbols": total_symbols,
            "success": success_count,
            "errors": error_count,
            "up_to_date": up_to_date_count,
            "total_records_inserted": total_inserted,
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
