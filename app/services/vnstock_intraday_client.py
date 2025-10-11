"""VNStock client for intraday and realtime data.

This module provides robust, production-ready functions to fetch:
1. Intraday tick-by-tick data (multiple pages if needed)
2. Realtime price board data

Design principles:
- Full pagination support to capture all intraday ticks
- Proper error handling and logging
- Rate limiting to prevent API throttling
- Data validation and sanitization
"""
import logging
from datetime import datetime, date, time as dt_time
from typing import List, Dict, Any, Optional
import asyncio
from decimal import Decimal

from tenacity import retry, stop_after_attempt, wait_exponential
import pandas as pd

from app.services.rate_limiter import intraday_rate_limiter

logger = logging.getLogger(__name__)

# Constants
DEFAULT_PAGE_SIZE = 5000  # vnstock supports up to 10000, use 5000 for stability
MAX_PAGES = 10  # Safety limit to prevent infinite loops
INTRADAY_COLUMNS_MAPPING = {
    # vnstock column name: our standardized name
    'time': 'time',
    'tradingTime': 'time',
    'price': 'price',
    'matchPrice': 'price',
    'volume': 'volume', 
    'matchVolume': 'volume',
    'changePercent': 'change_percent',
    'accumulatedVolume': 'accumulated_volume',
    'totalVolume': 'accumulated_volume',
    'side': 'side',
    'buyOrSell': 'side',
    'matchType': 'match_type',
    'type': 'match_type',
}


def _parse_trade_time(
    time_value: Any,
    trade_date: date
) -> Optional[datetime]:
    """
    Parse trade time from various formats to datetime.
    
    Args:
        time_value: Time value (string, datetime, or timestamp)
        trade_date: Trading date for context
        
    Returns:
        Parsed datetime or None if parsing fails
    """
    try:
        # Already datetime
        if isinstance(time_value, datetime):
            return time_value
        
        # String format
        if isinstance(time_value, str):
            time_value = time_value.strip()
            
            # Format: "2025-10-11 14:30:15" or "2025-10-11T14:30:15"
            if ' ' in time_value or 'T' in time_value:
                return datetime.fromisoformat(time_value.replace('T', ' '))
            
            # Format: "14:30:15"
            if ':' in time_value:
                time_parts = time_value.split(':')
                hour = int(time_parts[0])
                minute = int(time_parts[1])
                second = int(time_parts[2]) if len(time_parts) > 2 else 0
                
                return datetime.combine(
                    trade_date,
                    dt_time(hour, minute, second)
                )
        
        # pd.Timestamp
        if isinstance(time_value, pd.Timestamp):
            return time_value.to_pydatetime()
        
        logger.warning(f"Unknown time format: {type(time_value)} = {time_value}")
        return None
        
    except Exception as e:
        logger.error(f"Error parsing time '{time_value}': {e}")
        return None


def _normalize_column_name(col_name: str) -> str:
    """Map vnstock column names to standardized names."""
    return INTRADAY_COLUMNS_MAPPING.get(col_name, col_name)


def _parse_intraday_dataframe(
    df: pd.DataFrame,
    symbol: str,
    trade_date: date
) -> List[Dict[str, Any]]:
    """
    Parse intraday DataFrame into standardized records.
    
    Args:
        df: Raw DataFrame from vnstock
        symbol: Stock symbol
        trade_date: Trading date
        
    Returns:
        List of normalized tick records
    """
    if df is None or df.empty:
        return []
    
    records = []
    
    for idx, row in df.iterrows():
        try:
            # Extract time
            time_value = None
            for col in ['time', 'tradingTime', 'Time', 'TradingTime']:
                if col in row and pd.notna(row[col]):
                    time_value = row[col]
                    break
            
            if time_value is None:
                logger.warning(f"Row {idx}: No time column found, skipping")
                continue
            
            trade_time = _parse_trade_time(time_value, trade_date)
            if trade_time is None:
                logger.warning(f"Row {idx}: Failed to parse time '{time_value}', skipping")
                continue
            
            # Extract price
            price = None
            for col in ['price', 'matchPrice', 'Price', 'MatchPrice']:
                if col in row and pd.notna(row[col]):
                    price = float(row[col])
                    break
            
            if price is None or price <= 0:
                logger.warning(f"Row {idx}: Invalid price '{price}', skipping")
                continue
            
            # Extract volume
            volume = None
            for col in ['volume', 'matchVolume', 'Volume', 'MatchVolume']:
                if col in row and pd.notna(row[col]):
                    volume = int(row[col])
                    break
            
            if volume is None or volume <= 0:
                logger.warning(f"Row {idx}: Invalid volume '{volume}', skipping")
                continue
            
            # Optional fields
            change_percent = None
            for col in ['changePercent', 'ChangePercent', 'changePct']:
                if col in row and pd.notna(row[col]):
                    try:
                        change_percent = float(row[col])
                    except:
                        pass
                    break
            
            accumulated_volume = None
            for col in ['accumulatedVolume', 'AccumulatedVolume', 'totalVolume', 'TotalVolume']:
                if col in row and pd.notna(row[col]):
                    try:
                        accumulated_volume = int(row[col])
                    except:
                        pass
                    break
            
            side = None
            for col in ['side', 'Side', 'buyOrSell', 'BuyOrSell']:
                if col in row and pd.notna(row[col]):
                    side = str(row[col]).upper()
                    break
            
            match_type = None
            for col in ['matchType', 'MatchType', 'type', 'Type']:
                if col in row and pd.notna(row[col]):
                    match_type = str(row[col]).upper()
                    break
            
            # Build record
            record = {
                'trade_time': trade_time,
                'price': price,
                'volume': volume,
                'change_percent': change_percent,
                'accumulated_volume': accumulated_volume,
                'side': side,
                'match_type': match_type,
            }
            
            records.append(record)
            
        except Exception as e:
            logger.error(f"Error parsing row {idx} for {symbol}: {e}")
            logger.debug(f"Problematic row: {row.to_dict()}")
            continue
    
    return records


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=2, min=4, max=20),
)
def _fetch_intraday_data_vnstock(
    symbol: str,
    trade_date: date,
    page_size: int = DEFAULT_PAGE_SIZE,
    max_pages: int = MAX_PAGES
) -> List[Dict[str, Any]]:
    """
    Fetch ALL intraday tick data using vnstock with pagination.
    
    This function properly handles pagination to capture all ticks,
    not just the first 100 like the old buggy version.
    
    Args:
        symbol: Stock symbol (e.g., "HPG", "VCB")
        trade_date: Trading date as date object
        page_size: Records per page (max 5000 recommended)
        max_pages: Maximum pages to fetch (safety limit)
        
    Returns:
        List of all tick records for the trading day
        
    Raises:
        Exception: If vnstock API fails after retries
    """
    try:
        from vnstock import stock_intraday_data
        
        logger.info(f"📊 Fetching intraday data: {symbol} on {trade_date}, page_size={page_size}")
        
        all_records = []
        page_num = 0
        
        while page_num < max_pages:
            logger.debug(f"  Fetching page {page_num}...")
            
            # Call vnstock API
            # NOTE: vnstock's stock_intraday_data() lấy data của ngày HIỆN TẠI
            # Không có parameter để specify trade_date!
            # Đây là limitation của vnstock - chỉ lấy được intraday của ngày hôm nay
            df = stock_intraday_data(
                symbol=symbol,
                page_num=page_num,
                page_size=page_size
            )
            
            if df is None or df.empty:
                logger.debug(f"  Page {page_num} empty, stopping pagination")
                break
            
            # Parse records
            page_records = _parse_intraday_dataframe(df, symbol, trade_date)
            
            if not page_records:
                logger.debug(f"  Page {page_num} has no valid records, stopping")
                break
            
            all_records.extend(page_records)
            logger.debug(f"  Page {page_num}: {len(page_records)} records")
            
            # Check if we got less than page_size (last page)
            if len(df) < page_size:
                logger.debug(f"  Last page reached (got {len(df)} < {page_size})")
                break
            
            page_num += 1
        
        logger.info(f"✅ Fetched {len(all_records)} total intraday ticks for {symbol} ({page_num + 1} pages)")
        return all_records
        
    except ImportError as e:
        logger.error("❌ vnstock library not installed or wrong version")
        raise
    except Exception as e:
        logger.error(f"❌ Error fetching intraday data for {symbol}: {e}")
        raise


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=2, min=4, max=15),
)
def _fetch_realtime_price_vnstock(symbol: str) -> Optional[Dict[str, Any]]:
    """
    Fetch current realtime price data.
    
    Args:
        symbol: Stock symbol
        
    Returns:
        Dictionary with comprehensive realtime price data
    """
    try:
        from vnstock import price_board
        
        logger.info(f"💹 Fetching realtime price for {symbol}")
        
        # Call price_board API
        df = price_board(symbol)
        
        if df is None or df.empty:
            logger.warning(f"No realtime data for {symbol}")
            return None
        
        # Get first row (should only be one row for single symbol)
        row = df.iloc[0]
        
        # Extract all available fields with proper fallbacks
        data = {
            'last_price': _safe_float(row, ['lastPrice', 'close', 'price']),
            'last_volume': _safe_int(row, ['lastVolume', 'lastVol']),
            'last_time': datetime.now(),
            
            'reference_price': _safe_float(row, ['referencePrice', 'refPrice', 'ref']),
            'ceiling_price': _safe_float(row, ['ceilingPrice', 'ceiling', 'ceil']),
            'floor_price': _safe_float(row, ['floorPrice', 'floor']),
            
            'open_price': _safe_float(row, ['openPrice', 'open']),
            'high_price': _safe_float(row, ['highPrice', 'high', 'highest']),
            'low_price': _safe_float(row, ['lowPrice', 'low', 'lowest']),
            
            'total_volume': _safe_int(row, ['totalVolume', 'volume', 'vol']),
            'total_value': _safe_float(row, ['totalValue', 'value', 'totalVal']),
            
            'bid_price_1': _safe_float(row, ['bidPrice1', 'bid1', 'bidPrice']),
            'bid_volume_1': _safe_int(row, ['bidVolume1', 'bidVol1', 'bidVolume']),
            'ask_price_1': _safe_float(row, ['askPrice1', 'ask1', 'askPrice', 'offerPrice1']),
            'ask_volume_1': _safe_int(row, ['askVolume1', 'askVol1', 'askVolume', 'offerVolume1']),
            
            'change_value': _safe_float(row, ['change', 'changeValue', 'priceChange']),
            'change_percent': _safe_float(row, ['changePercent', 'changePct', 'percentChange']),
        }
        
        logger.info(f"✅ Realtime price for {symbol}: {data['last_price']} ({data['change_percent']}%)")
        return data
        
    except Exception as e:
        logger.error(f"❌ Error fetching realtime price for {symbol}: {e}")
        return None


def _safe_float(row: pd.Series, columns: List[str]) -> Optional[float]:
    """Safely extract float value from multiple possible column names."""
    for col in columns:
        if col in row and pd.notna(row[col]):
            try:
                return float(row[col])
            except (ValueError, TypeError):
                continue
    return None


def _safe_int(row: pd.Series, columns: List[str]) -> Optional[int]:
    """Safely extract int value from multiple possible column names."""
    for col in columns:
        if col in row and pd.notna(row[col]):
            try:
                return int(row[col])
            except (ValueError, TypeError):
                continue
    return None


async def fetch_intraday(
    symbol: str,
    trade_date: date
) -> List[Dict[str, Any]]:
    """
    Async wrapper to fetch ALL intraday tick data with rate limiting.
    
    **IMPORTANT**: vnstock only provides intraday data for TODAY.
    Historical intraday data is NOT available via vnstock API.
    
    Args:
        symbol: Stock symbol
        trade_date: Trading date (Note: vnstock ignores this, only returns today's data)
        
    Returns:
        List of ALL intraday tick records (properly paginated)
    """
    # Apply rate limiting
    await intraday_rate_limiter.acquire(symbol)
    
    # Fetch data in thread pool (vnstock is sync)
    records = await asyncio.to_thread(
        _fetch_intraday_data_vnstock,
        symbol,
        trade_date
    )
    
    return records


async def fetch_realtime_price(symbol: str) -> Optional[Dict[str, Any]]:
    """
    Async wrapper to fetch realtime price with rate limiting.
    
    Args:
        symbol: Stock symbol
        
    Returns:
        Dictionary with realtime price data
    """
    # Apply rate limiting
    await intraday_rate_limiter.acquire(symbol)
    
    # Fetch data in thread pool
    data = await asyncio.to_thread(
        _fetch_realtime_price_vnstock,
        symbol
    )
    
    return data
