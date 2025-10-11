"""Intraday data sync and query endpoints."""
import logging
from datetime import date, datetime, time, timedelta
from typing import List, Dict, Any, Optional
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.crud import (
    get_intraday_symbols,
    get_realtime_symbols,
    bulk_insert_intraday_data,
    upsert_realtime_price,
    create_sync_log,
    get_intraday_data,
    get_realtime_price,
)
from app.services.vnstock_intraday_client import fetch_intraday, fetch_realtime_price
from app.services.trading_calendar import is_trading_day

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/intraday", tags=["intraday"])


# ==================== Pydantic Models ====================

class IntradayTickResponse(BaseModel):
    """Response model for a single intraday tick."""
    symbol: str
    trade_time: datetime
    price: Decimal
    volume: int
    change_percent: Optional[Decimal] = None
    side: Optional[str] = None
    match_type: Optional[str] = None
    accumulated_volume: Optional[int] = None
    
    class Config:
        from_attributes = True


class RealtimePriceResponse(BaseModel):
    """Response model for realtime price data."""
    symbol: str
    last_price: Optional[Decimal] = None
    last_volume: Optional[int] = None
    last_time: Optional[datetime] = None
    
    reference_price: Optional[Decimal] = None
    ceiling_price: Optional[Decimal] = None
    floor_price: Optional[Decimal] = None
    
    open_price: Optional[Decimal] = None
    high_price: Optional[Decimal] = None
    low_price: Optional[Decimal] = None
    
    total_volume: Optional[int] = None
    total_value: Optional[Decimal] = None
    
    bid_price_1: Optional[Decimal] = None
    bid_volume_1: Optional[int] = None
    ask_price_1: Optional[Decimal] = None
    ask_volume_1: Optional[int] = None
    
    change_value: Optional[Decimal] = None
    change_percent: Optional[Decimal] = None
    
    updated_at: datetime
    
    class Config:
        from_attributes = True


class IntradaySyncRequest(BaseModel):
    """Request model for intraday data sync."""
    trade_date: Optional[date] = Field(
        default=None,
        description="Trading date (defaults to today if it's a trading day)"
    )


class IntradaySyncResponse(BaseModel):
    """Response model for intraday sync."""
    symbol: str
    trade_date: date
    status: str
    records_count: int
    message: str
    error: Optional[str] = None


class RealtimeSyncResponse(BaseModel):
    """Response model for realtime price sync."""
    total_symbols: int
    success_count: int
    failed_count: int
    errors: List[Dict[str, str]]


# ==================== Endpoints ====================

@router.post("/sync/{symbol}", response_model=IntradaySyncResponse)
async def sync_intraday_symbol(
    symbol: str,
    request: IntradaySyncRequest = IntradaySyncRequest(),
    session: AsyncSession = Depends(get_db)
):
    """
    Fetch and store ALL intraday tick data for a specific symbol.
    
    **IMPORTANT**: vnstock only provides intraday data for TODAY.
    Historical intraday data is NOT available.
    
    - **symbol**: Stock symbol (e.g., "HPG", "VCB", "VHM")
    - **trade_date**: Trading date (Note: vnstock API limitation - only returns today's data)
    
    Returns comprehensive sync statistics including total ticks fetched.
    """
    trade_date = request.trade_date or date.today()
    
    # CRITICAL: Warn if trying to fetch historical intraday data
    if trade_date != date.today():
        logger.warning(
            f"⚠️  Attempted to fetch intraday data for {trade_date}, "
            f"but vnstock only supports TODAY ({date.today()})"
        )
        return IntradaySyncResponse(
            symbol=symbol,
            trade_date=trade_date,
            status="error",
            records_count=0,
            message=f"vnstock API limitation: Can only fetch intraday data for TODAY ({date.today()}), not historical dates",
            error="API_LIMITATION"
        )
    
    # Check if it's a trading day
    if not is_trading_day(trade_date):
        raise HTTPException(
            status_code=400,
            detail=f"{trade_date} is not a trading day (weekend or holiday)"
        )
    
    # Fetch ALL intraday data from vnstock (with pagination)
    start_time = datetime.now()
    try:
        logger.info(f"🔄 Starting intraday sync for {symbol} on {trade_date}")
        
        tick_data = await fetch_intraday(symbol, trade_date)
        
        if not tick_data:
            await create_sync_log(
                session=session,
                sync_type="intraday",
                symbol=symbol,
                sync_date=trade_date,
                status="no_data",
                records_count=0,
                start_time=start_time,
                end_time=datetime.now()
            )
            return IntradaySyncResponse(
                symbol=symbol,
                trade_date=trade_date,
                status="no_data",
                records_count=0,
                message="No intraday data available (market may not have opened yet or no trades)"
            )
        
        # Insert into database
        records_count = await bulk_insert_intraday_data(
            session=session,
            symbol=symbol,
            trade_date=trade_date,
            rows=tick_data
        )
        
        # Log success
        await create_sync_log(
            session=session,
            sync_type="intraday",
            symbol=symbol,
            sync_date=trade_date,
            status="success",
            records_count=records_count,
            start_time=start_time,
            end_time=datetime.now()
        )
        
        return IntradaySyncResponse(
            symbol=symbol,
            trade_date=trade_date,
            status="success",
            records_count=records_count,
            message=f"Successfully synced {records_count} tick records"
        )
        
    except Exception as e:
        # Log error
        await create_sync_log(
            session=session,
            sync_type="intraday",
            symbol=symbol,
            sync_date=trade_date,
            status="error",
            records_count=0,
            error_message=str(e),
            start_time=start_time,
            end_time=datetime.now()
        )
        
        return IntradaySyncResponse(
            symbol=symbol,
            trade_date=trade_date,
            status="error",
            records_count=0,
            message="Failed to sync intraday data",
            error=str(e)
        )


@router.get("/{symbol}", response_model=List[IntradayTickResponse])
async def get_intraday_ticks(
    symbol: str,
    trade_date: date = Query(default=None, description="Trading date (defaults to today)"),
    from_time: Optional[time] = Query(default=None, description="Start time (HH:MM:SS)"),
    to_time: Optional[time] = Query(default=None, description="End time (HH:MM:SS)"),
    session: AsyncSession = Depends(get_db)
):
    """
    Query stored intraday tick data for a symbol.
    
    - **symbol**: Stock symbol
    - **trade_date**: Trading date (defaults to today)
    - **from_time**: Filter ticks from this time onwards
    - **to_time**: Filter ticks up to this time
    
    Returns list of tick records.
    """
    query_date = trade_date or date.today()
    
    # Build time range
    from_dt = datetime.combine(query_date, from_time or time(9, 0, 0))
    to_dt = datetime.combine(query_date, to_time or time(15, 0, 0))
    
    # Query database
    tick_records = await get_intraday_data(
        session=session,
        symbol=symbol,
        from_time=from_dt,
        to_time=to_dt
    )
    
    return [IntradayTickResponse.from_orm(record) for record in tick_records]


@router.get("/realtime/{symbol}", response_model=RealtimePriceResponse)
async def get_symbol_realtime_price(
    symbol: str,
    session: AsyncSession = Depends(get_db)
):
    """
    Get current stored realtime price for a symbol.
    
    Returns the most recent realtime price data from database.
    """
    price_data = await get_realtime_price(session, symbol)
    
    if not price_data:
        raise HTTPException(
            status_code=404,
            detail=f"No realtime price data found for symbol {symbol}"
        )
    
    return RealtimePriceResponse.from_orm(price_data)


@router.post("/realtime/sync", response_model=RealtimeSyncResponse)
async def sync_realtime_prices(
    symbols: Optional[List[str]] = Query(
        default=None,
        description="List of symbols to sync (defaults to all configured symbols)"
    ),
    session: AsyncSession = Depends(get_db)
):
    """
    Update realtime prices for configured symbols.
    
    - **symbols**: Optional list of symbols to sync. If not provided, syncs all symbols configured for realtime updates.
    
    Returns summary of sync operation.
    """
    # Get symbols to sync
    if not symbols:
        symbols = await get_realtime_symbols(session)
    
    if not symbols:
        raise HTTPException(
            status_code=400,
            detail="No symbols configured for realtime updates and no symbols provided"
        )
    
    success_count = 0
    failed_count = 0
    errors = []
    
    for symbol in symbols:
        try:
            # Fetch realtime price from vnstock
            price_data = await fetch_realtime_price(symbol)
            
            if price_data:
                # Store in database
                await upsert_realtime_price(session, symbol, price_data)
                success_count += 1
            else:
                failed_count += 1
                errors.append({
                    "symbol": symbol,
                    "error": "No realtime data available"
                })
                
        except Exception as e:
            failed_count += 1
            errors.append({
                "symbol": symbol,
                "error": str(e)
            })
    
    return RealtimeSyncResponse(
        total_symbols=len(symbols),
        success_count=success_count,
        failed_count=failed_count,
        errors=errors
    )


@router.post("/realtime/sync/{symbol}", response_model=RealtimePriceResponse)
async def sync_single_realtime_price(
    symbol: str,
    session: AsyncSession = Depends(get_db)
):
    """
    Fetch and update realtime price for a single symbol.
    
    Returns the updated realtime price data.
    """
    try:
        # Fetch from vnstock
        price_data = await fetch_realtime_price(symbol)
        
        if not price_data:
            raise HTTPException(
                status_code=404,
                detail=f"No realtime price data available for {symbol}"
            )
        
        # Store in database
        await upsert_realtime_price(session, symbol, price_data)
        
        # Return stored data
        stored_price = await get_realtime_price(session, symbol)
        return RealtimePriceResponse.from_orm(stored_price)
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to sync realtime price: {str(e)}"
        )
