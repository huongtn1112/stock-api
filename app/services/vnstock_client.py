"""
VNStock client for fetching stock data.

This module provides a clean, robust interface to vnstock library
following Google's best practices:

- Single Responsibility: Only handles data fetching
- Retry Logic: Automatic retry with exponential backoff
- Rate Limiting: Respects API limits
- Type Safety: Full type hints
- Logging: Comprehensive logging
- Error Handling: Graceful degradation

Author: Expert System
Version: 2.0.0
"""
import logging
from datetime import date, timedelta
from typing import List, Dict, Any, Optional

from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
)

from app.settings import settings
from app.services.rate_limiter import vnstock_rate_limiter, intraday_rate_limiter

logger = logging.getLogger(__name__)


def _parse_record(row: Any, symbol: str) -> Optional[Dict[str, Any]]:
    """
    Parse a single DataFrame row into standardized record format.
    
    This function handles various edge cases:
    - Missing values
    - Different date formats
    - Type conversions
    - Empty strings vs None
    
    Args:
        row: Pandas DataFrame row
        symbol: Stock symbol
        
    Returns:
        Parsed record dictionary or None if invalid
    """
    try:
        # Extract date
        date_val = row.get('time', row.get('date', None))
        if date_val is None:
            logger.warning(f"{symbol}: No date found in row")
            return None
        
        # Convert to string
        if hasattr(date_val, 'strftime'):
            date_str = date_val.strftime('%Y-%m-%d')
        else:
            date_str = str(date_val)[:10]  # YYYY-MM-DD
        
        # Helper to safely convert to float
        def safe_float(value) -> Optional[float]:
            if value is None or value == '':
                return None
            try:
                return float(value)
            except (ValueError, TypeError):
                return None
        
        # Helper to safely convert to int
        def safe_int(value) -> Optional[int]:
            if value is None or value == '':
                return None
            try:
                return int(value)
            except (ValueError, TypeError):
                return None
        
        record = {
            'symbol': symbol,
            'date': date_str,
            'open': safe_float(row.get('open')),
            'high': safe_float(row.get('high')),
            'low': safe_float(row.get('low')),
            'close': safe_float(row.get('close')),
            'volume': safe_int(row.get('volume')),
        }
        
        return record
        
    except Exception as e:
        logger.error(f"{symbol}: Error parsing row: {e}")
        return None


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=10),
    retry=retry_if_exception_type((ConnectionError, TimeoutError, ValueError)),
)
def _fetch_stock_data_vnstock3(
    symbol: str,
    start_date: str,
    end_date: str
) -> List[Dict[str, Any]]:
    """
    Fetch stock data using vnstock 3.x library with retry logic.
    
    This function implements:
    - Automatic retry on transient failures
    - Exponential backoff (2s, 4s, 10s)
    - Clean error handling
    - Data normalization
    
    Args:
        symbol: Stock symbol
        start_date: Start date in YYYY-MM-DD format
        end_date: End date in YYYY-MM-DD format
        
    Returns:
        List of dictionaries with OHLCV data
        
    Raises:
        ConnectionError: Network issues
        TimeoutError: Request timeout
        ValueError: Invalid data from API
    """
    try:
        from vnstock import Vnstock
        
        logger.info(f"📥 Fetching {symbol}: {start_date} → {end_date}")
        
        # Initialize vnstock
        stock = Vnstock().stock(symbol=symbol, source='VCI')
        
        # Fetch historical data
        df = stock.quote.history(start=start_date, end=end_date, interval='1D')
        
        if df is None or df.empty:
            logger.warning(f"⚠️  {symbol}: No data returned")
            return []
        
        # Reset index to get 'time' column
        if 'time' not in df.columns:
            df = df.reset_index()
        
        # Convert DataFrame to list of dicts using parser
        records = []
        for _, row in df.iterrows():
            record = _parse_record(row, symbol)
            if record:
                records.append(record)
        
        logger.info(f"✅ {symbol}: Fetched {len(records)} records")
        return records
        
    except Exception as e:
        logger.error(f"❌ {symbol}: Fetch failed - {type(e).__name__}: {e}")
        raise  # Re-raise to trigger retry


async def fetch_ohlcv(
    symbol: str,
    start_date: date,
    end_date: date,
    chunk_days: Optional[int] = None
) -> List[Dict[str, Any]]:
    """
    Fetch OHLCV data for a symbol with chunking for large date ranges.
    
    Args:
        symbol: Stock symbol
        start_date: Start date
        end_date: End date
        chunk_days: Days per chunk (default: from settings)
        
    Returns:
        List of dictionaries with stock data
    """
    if chunk_days is None:
        chunk_days = settings.CHUNK_DAYS
    
    all_records = []
    current_start = start_date
    while current_start <= end_date:
        current_end = min(
            current_start + timedelta(days=chunk_days - 1),
            end_date
        )
        
        start_str = current_start.strftime('%Y-%m-%d')
        end_str = current_end.strftime('%Y-%m-%d')
        
        # RATE LIMITING: Wait if necessary
        await vnstock_rate_limiter.acquire(symbol)
        
        # Fetch data for this chunk (synchronous call in async context)
        import asyncio
        records = await asyncio.to_thread(
            _fetch_stock_data_vnstock3,
            symbol,
            start_str,
            end_str
        )
        
        all_records.extend(records)
        
        # Move to next chunk
        current_start = current_end + timedelta(days=1)
    
    return all_records
