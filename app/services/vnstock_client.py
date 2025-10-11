"""VNStock client for fetching stock data."""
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
    
    Args:
        symbol: Stock symbol
        start_date: Start date in YYYY-MM-DD format
        end_date: End date in YYYY-MM-DD format
        
    Returns:
        List of dictionaries with OHLCV data
    """
    try:
        from vnstock import Vnstock
        
        logger.info(f"Fetching data for {symbol} from {start_date} to {end_date}")
        
        # Initialize vnstock
        stock = Vnstock().stock(symbol=symbol, source='VCI')
        
        # Fetch historical data
        df = stock.quote.history(start=start_date, end=end_date, interval='1D')
        
        if df is None or df.empty:
            logger.warning(f"No data returned for {symbol}")
            return []
        
        # Reset index to get 'time' column
        if 'time' not in df.columns:
            df = df.reset_index()
        
        # Convert DataFrame to list of dicts
        records = []
        for _, row in df.iterrows():
            try:
                # Get date
                date_val = row.get('time', row.get('date', None))
                if date_val is None:
                    logger.warning(f"No date found in row: {row.to_dict()}")
                    continue
                
                # Convert to string if needed
                if hasattr(date_val, 'strftime'):
                    date_str = date_val.strftime('%Y-%m-%d')
                else:
                    date_str = str(date_val)[:10]  # Take first 10 chars (YYYY-MM-DD)
                
                record = {
                    'symbol': symbol,
                    'date': date_str,
                    'open': float(row.get('open', 0)) if row.get('open') and row.get('open') != '' else None,
                    'high': float(row.get('high', 0)) if row.get('high') and row.get('high') != '' else None,
                    'low': float(row.get('low', 0)) if row.get('low') and row.get('low') != '' else None,
                    'close': float(row.get('close', 0)) if row.get('close') and row.get('close') != '' else None,
                    'volume': int(row.get('volume', 0)) if row.get('volume') and row.get('volume') != '' else None,
                }
                
                records.append(record)
                
            except Exception as e:
                logger.error(f"Error processing row for {symbol}: {e}, row: {row.to_dict()}")
                continue
        
        logger.info(f"Fetched {len(records)} records for {symbol}")
        return records
        
    except Exception as e:
        logger.error(f"Error fetching data for {symbol}: {type(e).__name__}: {e}")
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
