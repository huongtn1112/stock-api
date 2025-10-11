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
