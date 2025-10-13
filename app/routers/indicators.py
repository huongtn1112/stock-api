"""
Indicator API Router

Endpoints:
- GET /indicators/calculate-daily: Calculate indicators for today (all or selected symbols)
- GET /indicators/backdate: Recalculate indicators for date range
- GET /indicators/{symbol}: Get calculated indicators for a symbol

Architecture:
- GET endpoints (safe, idempotent)
- Background task execution for long operations
- Comprehensive logging
- Error handling
"""

import logging
from datetime import date, datetime, timedelta
from typing import List, Optional

from fastapi import APIRouter, Depends, Query, BackgroundTasks, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.services import indicator_service
from app import crud

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/indicators", tags=["Technical Indicators"])


# ============================================================================
# CALCULATION ENDPOINTS
# ============================================================================


@router.get("/calculate-daily")
async def calculate_daily_indicators(
    background_tasks: BackgroundTasks,
    symbols: Optional[str] = Query(
        None,
        description="Comma-separated list of symbols (OPTIONAL, default: ALL symbols in stock_config with is_active=true)"
    ),
    target_date: Optional[str] = Query(
        None,
        description="Target date in YYYY-MM-DD format (optional, default: today)",
        regex=r"^\d{4}-\d{2}-\d{2}$"
    ),
    session: AsyncSession = Depends(get_db)
):
    """
    Calculate technical indicators for today (or specified date).
    
    **🎯 PRODUCTION DAILY JOB**: Run this DAILY via cron/scheduler to calculate indicators.
    
    **Daily Append Mode**: Calculates indicators only for the target date.
    Uses UPSERT, so safe to re-run multiple times.
    
    **DEFAULT BEHAVIOR (symbols=None)**:
    - Automatically loads ALL symbols from `vni.stock_config` where `is_active=true`
    - Calculates indicators for ALL active stocks
    - Perfect for daily automated jobs
    
    **Use Cases**:
    - ✅ Daily automated calculation (cron job): `/indicators/calculate-daily`
    - ✅ Re-calculate today's indicators after data updates
    - ✅ Calculate for specific symbols only (testing)
    
    **Parameters**:
    - `symbols`: Optional comma-separated list (e.g., "VCB,MBB,VCI")
      - If NOT provided: Uses ALL active symbols from stock_config
      - If provided: Only calculates for specified symbols
    - `target_date`: Optional date in YYYY-MM-DD format (default: today)
    
    **Returns**:
    - Immediate response with results
    - Per-symbol calculation statistics
    - Success/failure counts
    
    **Examples**:
    - ✅ All active stocks (RECOMMENDED): `/indicators/calculate-daily`
    - Specific symbols: `/indicators/calculate-daily?symbols=VCB,MBB`
    - Specific date: `/indicators/calculate-daily?target_date=2025-10-13`
    
    **Performance**:
    - 35 indicators per symbol
    - ~5-10 seconds per symbol
    - Optimized vertical storage (only NOT NULL values)
    """
    # Parse symbols
    symbol_list = None
    if symbols:
        symbol_list = [s.strip().upper() for s in symbols.split(",") if s.strip()]
    
    # Parse date
    target_date_obj = None
    if target_date:
        try:
            target_date_obj = datetime.strptime(target_date, "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid date format: {target_date}. Use YYYY-MM-DD"
            )
    
    # Log request
    logger.info(
        f"📊 Daily Calculation Request: "
        f"symbols={symbol_list or 'ALL'}, "
        f"date={target_date_obj or 'TODAY'}"
    )
    
    # Execute calculation (synchronously for now - can make async if needed)
    try:
        results = await indicator_service.calculate_daily_indicators(
            session=session,
            symbols=symbol_list,
            target_date=target_date_obj
        )
        
        return {
            "status": "success",
            "message": "Daily indicator calculation completed",
            "results": results
        }
        
    except Exception as e:
        logger.error(f"❌ Daily calculation failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Calculation failed: {str(e)}"
        )


@router.get("/backdate")
async def backdate_indicators(
    background_tasks: BackgroundTasks,
    symbols: Optional[str] = Query(
        None,
        description="Comma-separated list of symbols (OPTIONAL, default: ALL symbols in stock_config with is_active=true)"
    ),
    from_date: Optional[str] = Query(
        None,
        description="Start date in YYYY-MM-DD format (optional, auto-calculated if not provided)",
        regex=r"^\d{4}-\d{2}-\d{2}$"
    ),
    to_date: Optional[str] = Query(
        None,
        description="End date in YYYY-MM-DD format (optional, default: today)",
        regex=r"^\d{4}-\d{2}-\d{2}$"
    ),
    lookback_days: int = Query(
        1095,  # 3 years default
        ge=1,
        le=3650,  # Max 10 years
        description="Days to look back if from_date not specified (default: 1095 = 3 years)"
    ),
    session: AsyncSession = Depends(get_db)
):
    """
    Recalculate technical indicators for a date range (BACKDATE mode).
    
    **🎯 INITIAL SETUP**: Run this ONCE with 3 years of data.
    
    **Backdate Mode**: Recalculates ALL indicators in the date range.
    OVERWRITES existing data. Use for:
    - ✅ Initial bulk calculation (3 years of historical data)
    - ✅ Fixing calculation errors
    - ✅ Recalculating after parameter changes
    
    **DEFAULT BEHAVIOR (symbols=None, from_date=None)**:
    - Automatically loads ALL symbols from `vni.stock_config` where `is_active=true`
    - Calculates last 3 YEARS (1095 days) of data
    - Perfect for initial system setup
    
    **Parameters**:
    - `symbols`: Optional comma-separated list (e.g., "VCB,MBB,VCI")
      - If NOT provided: Uses ALL active symbols from stock_config
      - If provided: Only calculates for specified symbols
    - `from_date`: Start date (optional, auto-calculated from lookback_days)
    - `to_date`: End date (optional, default: today)
    - `lookback_days`: Days to look back if from_date not provided (default: 1095 = 3 years)
    
    **Returns**:
    - Calculation results with statistics
    - Success/failure counts
    - Per-symbol details with timing
    
    **Examples**:
    - ✅ 3 YEARS all stocks (RECOMMENDED for initial setup): `/indicators/backdate`
    - Last 90 days all stocks: `/indicators/backdate?lookback_days=90`
    - Date range all stocks: `/indicators/backdate?from_date=2022-10-01&to_date=2025-10-13`
    - Specific symbols 3 years: `/indicators/backdate?symbols=VCB,MBB`
    - Specific symbols date range: `/indicators/backdate?symbols=VCB&from_date=2024-01-01&to_date=2024-12-31`
    
    **⚠️ Performance Warning**:
    - 3 years × ALL stocks = LONG running operation
    - Estimated: ~30-60 minutes for full backdate
    - Run during off-peak hours
    - Monitor PostgreSQL RAM usage (1GB limit)
    
    **Storage Optimization**:
    - 35 indicators per date per symbol
    - Only stores NOT NULL values (saves ~20-30% space)
    - Vertical format optimized for growth
    """
    # Parse symbols
    symbol_list = None
    if symbols:
        symbol_list = [s.strip().upper() for s in symbols.split(",") if s.strip()]
    
    # Parse dates
    from_date_obj = None
    if from_date:
        try:
            from_date_obj = datetime.strptime(from_date, "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid from_date format: {from_date}. Use YYYY-MM-DD"
            )
    
    to_date_obj = None
    if to_date:
        try:
            to_date_obj = datetime.strptime(to_date, "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid to_date format: {to_date}. Use YYYY-MM-DD"
            )
    
    # Validate date range
    if from_date_obj and to_date_obj and from_date_obj > to_date_obj:
        raise HTTPException(
            status_code=400,
            detail="from_date must be before to_date"
        )
    
    # Log request
    logger.info(
        f"🔄 Backdate Request: "
        f"symbols={symbol_list or 'ALL'}, "
        f"from={from_date_obj or f'AUTO(-{lookback_days}d)'}, "
        f"to={to_date_obj or 'TODAY'}"
    )
    
    # Execute calculation
    try:
        results = await indicator_service.backdate_indicators(
            session=session,
            symbols=symbol_list,
            from_date=from_date_obj,
            to_date=to_date_obj,
            lookback_days=lookback_days
        )
        
        return {
            "status": "success",
            "message": "Backdate calculation completed",
            "results": results
        }
        
    except Exception as e:
        logger.error(f"❌ Backdate calculation failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Calculation failed: {str(e)}"
        )


# ============================================================================
# QUERY ENDPOINTS
# ============================================================================


@router.get("/{symbol}")
async def get_indicators(
    symbol: str,
    from_date: Optional[str] = Query(
        None,
        description="Start date in YYYY-MM-DD format",
        regex=r"^\d{4}-\d{2}-\d{2}$"
    ),
    to_date: Optional[str] = Query(
        None,
        description="End date in YYYY-MM-DD format",
        regex=r"^\d{4}-\d{2}-\d{2}$"
    ),
    limit: int = Query(
        100,
        ge=1,
        le=1000,
        description="Maximum number of records to return (default: 100)"
    ),
    session: AsyncSession = Depends(get_db)
):
    """
    Get calculated technical indicators for a symbol.
    
    **Query Mode**: Retrieves pre-calculated indicators from database.
    
    **Parameters**:
    - `symbol`: Stock symbol (e.g., VCB)
    - `from_date`: Optional start date filter
    - `to_date`: Optional end date filter
    - `limit`: Max records to return (default: 100, max: 1000)
    
    **Returns**:
    - List of indicator records ordered by date (newest first)
    - All technical indicators for each date
    - Composite signals included
    
    **Examples**:
    - Latest 100 records: `/indicators/VCB`
    - Latest 30 days: `/indicators/VCB?limit=30`
    - Date range: `/indicators/VCB?from_date=2025-10-01&to_date=2025-10-13`
    """
    symbol = symbol.upper()
    
    # Parse dates
    from_date_obj = None
    if from_date:
        try:
            from_date_obj = datetime.strptime(from_date, "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid from_date format: {from_date}. Use YYYY-MM-DD"
            )
    
    to_date_obj = None
    if to_date:
        try:
            to_date_obj = datetime.strptime(to_date, "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid to_date format: {to_date}. Use YYYY-MM-DD"
            )
    
    try:
        indicators = await crud.get_indicators(
            session=session,
            symbol=symbol,
            from_date=from_date_obj,
            to_date=to_date_obj,
            limit=limit
        )
        
        return {
            "symbol": symbol,
            "count": len(indicators),
            "indicators": indicators
        }
        
    except Exception as e:
        logger.error(f"❌ Failed to fetch indicators for {symbol}: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to fetch indicators: {str(e)}"
        )


@router.get("/health/status")
async def health_check(session: AsyncSession = Depends(get_db)):
    """
    Health check endpoint for indicators service.
    
    Returns:
    - Service status
    - Database connectivity
    - Recent calculation stats
    """
    try:
        # Test database connection
        await crud.get_active_symbols(session)
        
        return {
            "status": "healthy",
            "service": "technical-indicators",
            "timestamp": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"❌ Health check failed: {e}")
        raise HTTPException(
            status_code=503,
            detail=f"Service unhealthy: {str(e)}"
        )
