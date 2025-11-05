"""CRUD operations for database."""
from datetime import datetime, date
from typing import List, Set, Dict, Any, Optional
from decimal import Decimal

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.dialects.postgresql import insert

from app.models import (
    StockConfig, 
    StockData,
    StockDataDetailConfig,
    StockDataDetail,
    StockRealtimePrice,
    SyncLog,
    MissingDay,
)


async def get_active_symbols(session: AsyncSession) -> List[str]:
    """
    Get list of active stock symbols from stock_config.
    
    Args:
        session: Database session
        
    Returns:
        List of active symbol strings
    """
    stmt = select(StockConfig.symbol).where(StockConfig.is_active == True)
    result = await session.execute(stmt)
    symbols = result.scalars().all()
    return list(symbols)


async def get_existing_dates(
    session: AsyncSession,
    symbol: str,
    from_date: date,
    to_date: date
) -> Set[date]:
    """
    Get set of existing trade dates for a symbol in date range.
    
    Args:
        session: Database session
        symbol: Stock symbol
        from_date: Start date
        to_date: End date
        
    Returns:
        Set of existing dates (as date objects)
    """
    from_dt = datetime.combine(from_date, datetime.min.time())
    to_dt = datetime.combine(to_date, datetime.max.time())
    
    stmt = (
        select(StockData.date)
        .where(
            StockData.symbol == symbol,
            StockData.date >= from_dt,
            StockData.date <= to_dt
        )
    )
    result = await session.execute(stmt)
    dates = result.scalars().all()
    # Convert datetime to date
    return {d.date() if isinstance(d, datetime) else d for d in dates if d}


async def bulk_upsert_stock_data(
    session: AsyncSession,
    rows: List[Dict[str, Any]]
) -> int:
    """
    Bulk upsert stock data with ON CONFLICT handling.
    
    OPTIMIZED: Better rowcount handling for accurate reporting.
    FIX: Deduplicate rows by (symbol, date) to prevent CardinalityViolation.
    
    Args:
        session: Database session
        rows: List of dictionaries with stock data
        
    Returns:
        Number of rows affected
    """
    if not rows:
        return 0
    
    # Convert date strings to datetime objects and ensure proper types
    processed_rows = []
    for row in rows:
        # Convert trade_date string to datetime
        if 'date' in row and isinstance(row['date'], str):
            row['date'] = datetime.fromisoformat(row['date'])
        elif 'date' in row and isinstance(row['date'], date):
            row['date'] = datetime.combine(row['date'], datetime.min.time())
        
        # Ensure numeric values are proper floats
        for key in ['open', 'high', 'low', 'close']:
            if key in row and row[key] is not None:
                row[key] = float(row[key])
        
        # Ensure volume is int
        if 'volume' in row and row['volume'] is not None:
            row['volume'] = int(row['volume'])
        
        processed_rows.append(row)
    
    # FIX: Deduplicate by (symbol, date) - keep the last occurrence
    # This prevents CardinalityViolation when multiple rows conflict with same PK
    seen_keys = set()
    deduplicated_rows = []
    for row in reversed(processed_rows):  # Reverse to keep last occurrence
        key = (row['symbol'], row['date'])
        if key not in seen_keys:
            seen_keys.add(key)
            deduplicated_rows.append(row)
    
    deduplicated_rows.reverse()  # Restore original order
    
    # Log deduplication if it occurred
    if len(deduplicated_rows) < len(processed_rows):
        from app.settings import settings
        import logging
        logger = logging.getLogger(__name__)
        logger.warning(f"Deduplicated {len(processed_rows) - len(deduplicated_rows)} duplicate rows in bulk_upsert_stock_data")
    
    if not deduplicated_rows:
        return 0
    
    stmt = insert(StockData).values(deduplicated_rows)
    
    # Define update columns (all except primary keys)
    update_dict = {
        'open': stmt.excluded.open,
        'high': stmt.excluded.high,
        'low': stmt.excluded.low,
        'close': stmt.excluded.close,
        'volume': stmt.excluded.volume,
    }
    
    stmt = stmt.on_conflict_do_update(
        constraint='stock_data_symbol_date_unique',
        set_=update_dict
    )
    
    result = await session.execute(stmt)
    await session.commit()
    
    # Return number of unique rows we attempted to insert
    return len(deduplicated_rows)


# ==================== Intraday Data CRUD ====================

async def get_intraday_symbols(
    session: AsyncSession,
    enable_intraday: bool = True,
    is_active: bool = True
) -> List[str]:
    """Get list of symbols configured for intraday data fetching."""
    stmt = select(StockDataDetailConfig.symbol).where(
        StockDataDetailConfig.is_active == is_active,
        StockDataDetailConfig.enable_intraday == enable_intraday
    ).order_by(StockDataDetailConfig.priority.desc(), StockDataDetailConfig.symbol)
    
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def get_realtime_symbols(
    session: AsyncSession,
    enable_realtime: bool = True,
    is_active: bool = True
) -> List[str]:
    """Get list of symbols configured for realtime price updates."""
    stmt = select(StockDataDetailConfig.symbol).where(
        StockDataDetailConfig.is_active == is_active,
        StockDataDetailConfig.enable_realtime == enable_realtime
    ).order_by(StockDataDetailConfig.priority.desc(), StockDataDetailConfig.symbol)
    
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def bulk_insert_intraday_data(
    session: AsyncSession,
    symbol: str,
    trade_date: date,
    rows: List[Dict[str, Any]]
) -> int:
    """
    Bulk insert intraday tick data for a symbol on a specific date.
    Ignores duplicates based on (symbol, trade_time).
    
    Args:
        session: Database session
        symbol: Stock symbol
        trade_date: Trading date
        rows: List of dicts with tick data
        
    Returns:
        Number of rows inserted (approximate)
    """
    if not rows:
        return 0
    
    # Convert data for bulk insert
    insert_rows = []
    for row in rows:
        insert_rows.append({
            'symbol': symbol,
            'trade_time': row['trade_time'],
            'price': row['price'],
            'volume': row['volume'],
            'change_percent': row.get('change_percent'),
            'side': row.get('side'),
            'match_type': row.get('match_type'),
            'accumulated_volume': row.get('accumulated_volume'),
            'created_at': datetime.utcnow(),
        })
    
    # Use INSERT ... ON CONFLICT DO NOTHING to ignore duplicates
    stmt = insert(StockDataDetail).values(insert_rows)
    stmt = stmt.on_conflict_do_nothing(
        index_elements=['symbol', 'trade_time']
    )
    
    result = await session.execute(stmt)
    await session.commit()
    
    return len(rows)


async def upsert_realtime_price(
    session: AsyncSession,
    symbol: str,
    price_data: Dict[str, Any]
) -> None:
    """
    Upsert realtime price data for a symbol.
    
    Args:
        session: Database session
        symbol: Stock symbol
        price_data: Dict with realtime price fields
    """
    insert_data = {
        'symbol': symbol,
        'last_price': price_data.get('last_price'),
        'last_volume': price_data.get('last_volume'),
        'last_time': price_data.get('last_time'),
        'reference_price': price_data.get('reference_price'),
        'ceiling_price': price_data.get('ceiling_price'),
        'floor_price': price_data.get('floor_price'),
        'open_price': price_data.get('open_price'),
        'high_price': price_data.get('high_price'),
        'low_price': price_data.get('low_price'),
        'total_volume': price_data.get('total_volume'),
        'total_value': price_data.get('total_value'),
        'bid_price_1': price_data.get('bid_price_1'),
        'bid_volume_1': price_data.get('bid_volume_1'),
        'ask_price_1': price_data.get('ask_price_1'),
        'ask_volume_1': price_data.get('ask_volume_1'),
        'change_value': price_data.get('change_value'),
        'change_percent': price_data.get('change_percent'),
        'updated_at': datetime.utcnow(),
    }
    
    stmt = insert(StockRealtimePrice).values(insert_data)
    
    # Update all fields on conflict
    update_dict = {k: v for k, v in insert_data.items() if k != 'symbol'}
    stmt = stmt.on_conflict_do_update(
        index_elements=['symbol'],
        set_=update_dict
    )
    
    await session.execute(stmt)
    await session.commit()


async def create_sync_log(
    session: AsyncSession,
    sync_type: str,
    symbol: Optional[str],
    sync_date: date,
    status: str,
    records_count: int = 0,
    error_message: Optional[str] = None,
    start_time: Optional[datetime] = None,
    end_time: Optional[datetime] = None,
) -> None:
    """Create a sync log entry."""
    log_data = {
        'sync_type': sync_type,
        'symbol': symbol,
        'sync_date': sync_date,
        'status': status,
        'records_count': records_count,
        'error_message': error_message,
        'start_time': start_time,
        'end_time': end_time,
        'created_at': datetime.utcnow(),
    }
    
    stmt = insert(SyncLog).values(log_data)
    await session.execute(stmt)
    await session.commit()


async def get_intraday_data(
    session: AsyncSession,
    symbol: str,
    from_time: datetime,
    to_time: datetime
) -> List[StockDataDetail]:
    """
    Query intraday tick data for a symbol in time range.
    
    Args:
        session: Database session
        symbol: Stock symbol
        from_time: Start datetime
        to_time: End datetime
        
    Returns:
        List of StockDataDetail records
    """
    stmt = (
        select(StockDataDetail)
        .where(
            StockDataDetail.symbol == symbol,
            StockDataDetail.trade_time >= from_time,
            StockDataDetail.trade_time <= to_time
        )
        .order_by(StockDataDetail.trade_time)
    )
    
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def get_realtime_price(
    session: AsyncSession,
    symbol: str
) -> Optional[StockRealtimePrice]:
    """Get current realtime price for a symbol."""
    stmt = select(StockRealtimePrice).where(StockRealtimePrice.symbol == symbol)
    result = await session.execute(stmt)
    return result.scalar_one_or_none()


async def update_symbol_status(
    session: AsyncSession,
    symbol: str,
    is_active: bool
) -> None:
    """
    Update the active status of a symbol in stock_config.
    
    Args:
        session: Database session
        symbol: Stock symbol
        is_active: New active status
    """
    from sqlalchemy import update
    
    stmt = (
        update(StockConfig)
        .where(StockConfig.symbol == symbol)
        .values(is_active=is_active)
    )
    
    await session.execute(stmt)
    await session.commit()


# Missing Days CRUD Operations

async def get_missing_days(
    session: AsyncSession,
    from_date: Optional[date] = None,
    to_date: Optional[date] = None
) -> List[MissingDay]:
    """
    Get missing days within a date range.
    
    Args:
        session: Database session
        from_date: Optional start date
        to_date: Optional end date
        
    Returns:
        List of MissingDay objects
    """
    stmt = select(MissingDay)
    
    if from_date:
        stmt = stmt.where(MissingDay.date >= from_date)
    if to_date:
        stmt = stmt.where(MissingDay.date <= to_date)
    
    stmt = stmt.order_by(MissingDay.date)
    
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def add_missing_day(
    session: AsyncSession,
    missing_date: date,
    reason: str
) -> MissingDay:
    """
    Add a new missing day.
    
    Args:
        session: Database session
        missing_date: Date to mark as missing
        reason: Reason for the missing day
        
    Returns:
        Created MissingDay object
    """
    missing_day = MissingDay(date=missing_date, reason=reason)
    session.add(missing_day)
    await session.commit()
    await session.refresh(missing_day)
    return missing_day


async def remove_missing_day(
    session: AsyncSession,
    missing_date: date
) -> None:
    """
    Remove a missing day.
    
    Args:
        session: Database session
        missing_date: Date to remove from missing days
    """
    from sqlalchemy import delete
    
    stmt = delete(MissingDay).where(MissingDay.date == missing_date)
    await session.execute(stmt)
    await session.commit()


async def is_date_missing(
    session: AsyncSession,
    check_date: date
) -> bool:
    """
    Check if a date is marked as missing.
    
    Args:
        session: Database session
        check_date: Date to check
        
    Returns:
        True if date is missing, False otherwise
    """
    stmt = select(MissingDay).where(MissingDay.date == check_date)
    result = await session.execute(stmt)
    return result.scalar_one_or_none() is not None


# ============================================================================
# INDICATOR CRUD OPERATIONS
# ============================================================================


async def get_stock_data_for_indicators(
    session: AsyncSession,
    symbol: str,
    from_date: Optional[date] = None,
    to_date: Optional[date] = None,
    limit: Optional[int] = None
) -> List[Dict[str, Any]]:
    """
    Get stock price data for indicator calculation.
    
    Args:
        session: Database session
        symbol: Stock symbol
        from_date: Start date (optional)
        to_date: End date (optional)
        limit: Maximum number of records (optional)
        
    Returns:
        List of dictionaries with OHLCV data
    """
    stmt = (
        select(
            StockData.symbol,
            StockData.date,
            StockData.open,
            StockData.high,
            StockData.low,
            StockData.close,
            StockData.volume
        )
        .where(StockData.symbol == symbol)
        .order_by(StockData.date.asc())
    )
    
    if from_date:
        from_dt = datetime.combine(from_date, datetime.min.time())
        stmt = stmt.where(StockData.date >= from_dt)
    
    if to_date:
        to_dt = datetime.combine(to_date, datetime.max.time())
        stmt = stmt.where(StockData.date <= to_dt)
    
    if limit:
        stmt = stmt.limit(limit)
    
    result = await session.execute(stmt)
    rows = result.mappings().all()
    
    # Convert to list of dicts
    return [dict(row) for row in rows]


async def bulk_upsert_indicators(
    session: AsyncSession,
    rows: List[Dict[str, Any]]
) -> int:
    """
    Bulk upsert indicator values (VERTICAL FORMAT) - OPTIMIZED.
    
    Uses PostgreSQL UPSERT (INSERT ... ON CONFLICT DO UPDATE).
    Accepts wide-format data and converts to vertical format.
    
    OPTIMIZATION: Only stores NOT NULL and NOT NaN values to save space.
    
    Args:
        session: Database session
        rows: List of dictionaries with indicator data (wide format from calculator)
        
    Returns:
        Number of indicator values inserted/updated
    """
    if not rows:
        return 0
    
    from app.models import IndicatorValue
    from sqlalchemy.dialects.postgresql import insert
    import pandas as pd
    import numpy as np
    
    # Convert wide format to vertical format
    vertical_rows = []
    for row in rows:
        symbol = row.get('symbol')
        date_val = row.get('date')
        
        # Convert datetime to date if needed
        if isinstance(date_val, datetime):
            date_val = date_val.date()
        
        # Extract all indicator values
        for key, value in row.items():
            if key in ['symbol', 'date']:
                continue
            
            # ✅ OPTIMIZATION: Skip None, NaN, inf values (save storage)
            if value is None or pd.isna(value) or (isinstance(value, float) and np.isinf(value)):
                continue
            
            # Determine if numeric or text
            if isinstance(value, str):
                vertical_rows.append({
                    'symbol': symbol,
                    'date': date_val,
                    'indicator_name': key,
                    'value_numeric': None,
                    'value_text': value
                })
            else:
                vertical_rows.append({
                    'symbol': symbol,
                    'date': date_val,
                    'indicator_name': key,
                    'value_numeric': float(value),
                    'value_text': None
                })
    
    if not vertical_rows:
        return 0
    
    # ✅ OPTIMIZATION: Batch inserts to avoid massive SQL queries
    # Split into chunks of 1000 to avoid PostgreSQL parameter limits
    BATCH_SIZE = 1000
    total_inserted = 0
    
    for i in range(0, len(vertical_rows), BATCH_SIZE):
        batch = vertical_rows[i:i + BATCH_SIZE]
        
        # Batch insert with UPSERT
        stmt = insert(IndicatorValue).values(batch)
        
        # Update on conflict
        stmt = stmt.on_conflict_do_update(
            constraint='uq_indicator_values',
            set_={
                'value_numeric': stmt.excluded.value_numeric,
                'value_text': stmt.excluded.value_text,
                'calculated_at': datetime.utcnow()
            }
        )
        
        await session.execute(stmt)
        total_inserted += len(batch)
    
    await session.commit()
    
    return total_inserted


async def get_indicators(
    session: AsyncSession,
    symbol: str,
    from_date: Optional[date] = None,
    to_date: Optional[date] = None,
    limit: Optional[int] = None
) -> List[Dict[str, Any]]:
    """
    Get calculated indicators for a symbol (VERTICAL FORMAT -> WIDE FORMAT).
    
    Converts vertical storage to wide format for easy consumption.
    
    Args:
        session: Database session
        symbol: Stock symbol
        from_date: Start date (optional)
        to_date: End date (optional)
        limit: Maximum number of date records (optional)
        
    Returns:
        List of dictionaries with indicator data in wide format
    """
    from app.models import IndicatorValue
    from sqlalchemy import func
    
    # Get distinct dates first
    date_stmt = (
        select(IndicatorValue.date)
        .where(IndicatorValue.symbol == symbol)
        .distinct()
        .order_by(IndicatorValue.date.desc())
    )
    
    if from_date:
        date_stmt = date_stmt.where(IndicatorValue.date >= from_date)
    if to_date:
        date_stmt = date_stmt.where(IndicatorValue.date <= to_date)
    if limit:
        date_stmt = date_stmt.limit(limit)
    
    date_result = await session.execute(date_stmt)
    dates = [row[0] for row in date_result.fetchall()]
    
    if not dates:
        return []
    
    # Get all indicator values for these dates
    stmt = (
        select(IndicatorValue)
        .where(
            IndicatorValue.symbol == symbol,
            IndicatorValue.date.in_(dates)
        )
        .order_by(IndicatorValue.date.desc(), IndicatorValue.indicator_name)
    )
    
    result = await session.execute(stmt)
    indicator_values = result.scalars().all()
    
    # Convert to wide format (pivot)
    wide_data = {}
    for iv in indicator_values:
        date_key = str(iv.date)
        if date_key not in wide_data:
            wide_data[date_key] = {
                'symbol': iv.symbol,
                'date': iv.date
            }
        
        # Use appropriate value
        value = iv.value_text if iv.value_text is not None else iv.value_numeric
        wide_data[date_key][iv.indicator_name] = value
    
    # Convert to list and sort by date descending
    result_list = list(wide_data.values())
    result_list.sort(key=lambda x: x['date'], reverse=True)
    
    return result_list


async def delete_indicators_in_range(
    session: AsyncSession,
    symbol: str,
    from_date: date,
    to_date: date
) -> int:
    """
    Delete indicators for a symbol in a date range (for backdate recalculation).
    
    Args:
        session: Database session
        symbol: Stock symbol
        from_date: Start date
        to_date: End date
        
    Returns:
        Number of indicator values deleted
    """
    from sqlalchemy import delete
    from app.models import IndicatorValue
    
    stmt = delete(IndicatorValue).where(
        IndicatorValue.symbol == symbol,
        IndicatorValue.date >= from_date,
        IndicatorValue.date <= to_date
    )
    
    result = await session.execute(stmt)
    await session.commit()
    
    return result.rowcount or 0


async def log_indicator_calculation(
    session: AsyncSession,
    symbol: str,
    calculation_type: str,
    from_date: date,
    to_date: date,
    records_calculated: int,
    duration_seconds: float,
    status: str = "success",
    error_message: Optional[str] = None
) -> None:
    """
    Log indicator calculation to audit table.
    
    Args:
        session: Database session
        symbol: Stock symbol
        calculation_type: Type of calculation (daily/backdate)
        from_date: Start date
        to_date: End date
        records_calculated: Number of indicator values calculated
        duration_seconds: Calculation duration in seconds
        status: Calculation status
        error_message: Error message if failed
    """
    from app.models import IndicatorCalculationLog
    from decimal import Decimal
    
    log_entry = IndicatorCalculationLog(
        symbol=symbol,
        calculation_type=calculation_type,
        from_date=from_date,
        to_date=to_date,
        records_calculated=records_calculated,
        duration_seconds=Decimal(str(duration_seconds)),
        status=status,
        error_message=error_message
    )
    
    session.add(log_entry)
    await session.commit()


async def get_trading_days(
    session: AsyncSession,
    from_date: date,
    to_date: date
) -> List[date]:
    """
    Get list of trading days (dates with stock data) in date range.
    
    Args:
        session: Database session
        from_date: Start date
        to_date: End date
        
    Returns:
        List of trading dates (sorted ascending)
    """
    from app.models import StockData
    
    stmt = (
        select(StockData.date)
        .where(
            StockData.date >= from_date,
            StockData.date <= to_date
        )
        .distinct()
        .order_by(StockData.date)
    )
    
    result = await session.execute(stmt)
    trading_days = [row[0] for row in result.fetchall()]
    
    return trading_days


async def get_stock_data_range(
    session: AsyncSession,
    symbol: str,
    from_date: date,
    to_date: date
) -> List[Dict[str, Any]]:
    """
    Get stock data for a symbol in date range (for indicator calculation).
    
    Args:
        session: Database session
        symbol: Stock symbol
        from_date: Start date
        to_date: End date
        
    Returns:
        List of stock data records (OHLCV format)
    """
    stmt = (
        select(StockData)
        .where(
            StockData.symbol == symbol,
            StockData.date >= from_date,
            StockData.date <= to_date
        )
        .order_by(StockData.date)
    )
    
    result = await session.execute(stmt)
    stock_data = result.scalars().all()
    
    # Convert to dict format for indicator calculator
    data_list = [
        {
            "date": row.date,
            "open": float(row.open) if row.open else None,
            "high": float(row.high) if row.high else None,
            "low": float(row.low) if row.low else None,
            "close": float(row.close) if row.close else None,
            "volume": int(row.volume) if row.volume else 0
        }
        for row in stock_data
    ]
    
    return data_list

