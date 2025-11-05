"""
Indicator Cache Service - Precomputed Indicators with TTL

Architecture Principles:
1. Single Responsibility: Manage indicator cache lifecycle
2. Performance: <10ms cache hits, <100ms cache misses
3. TTL-based: Auto-expiration after 30-60 minutes
4. Version-aware: Track calculation formula changes
5. Batch operations: Efficient bulk insert/update

Integration:
- indicator_service.py: Call cache before calculating
- indicator_calculator.py: Write to cache after calculation
"""

import logging
from datetime import date, datetime, timedelta
from typing import Dict, List, Optional, Set
from decimal import Decimal

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

# Cache configuration
DEFAULT_TTL_MINUTES = 45  # Cache expires after 45 minutes
CALCULATION_VERSION = "v1.0"  # Increment when formula changes


class IndicatorCacheService:
    """
    Service for managing precomputed indicator cache.
    
    Workflow:
    1. API Request -> Check cache first
    2. Cache HIT -> Return immediately (< 10ms)
    3. Cache MISS -> Calculate -> Store in cache -> Return
    4. Cache EXPIRE -> Recalculate on next request
    
    Benefits:
    - 10-100x faster API response times
    - Reduced database load on stock_data
    - Reduced calculation overhead
    - TTL prevents stale data
    """
    
    def __init__(self, session: AsyncSession):
        """
        Initialize cache service.
        
        Args:
            session: Async SQLAlchemy session
        """
        self.session = session
    
    async def get_indicators(
        self,
        symbol: str,
        trade_date: date,
        indicator_names: Optional[List[str]] = None
    ) -> Dict[str, any]:
        """
        Get indicators from cache for given symbol/date.
        
        Args:
            symbol: Stock symbol
            trade_date: Trading date
            indicator_names: Specific indicators to fetch (None = all)
            
        Returns:
            Dict of indicator_name -> value
            Empty dict if cache miss
            
        Performance: ~10ms for single symbol/date
        """
        if indicator_names:
            # Fetch specific indicators
            query = text("""
                SELECT indicator_name, value_numeric, value_text
                FROM vni.indicator_cache
                WHERE symbol = :symbol
                  AND trade_date = :date
                  AND indicator_name = ANY(:names)
                  AND (expires_at IS NULL OR expires_at > NOW())
            """)
            params = {
                "symbol": symbol,
                "date": trade_date,
                "names": indicator_names
            }
        else:
            # Fetch all indicators
            query = text("""
                SELECT indicator_name, value_numeric, value_text
                FROM vni.indicator_cache
                WHERE symbol = :symbol
                  AND trade_date = :date
                  AND (expires_at IS NULL OR expires_at > NOW())
            """)
            params = {"symbol": symbol, "date": trade_date}
        
        result = await self.session.execute(query, params)
        rows = result.fetchall()
        
        indicators = {}
        for row in rows:
            name, numeric_val, text_val = row
            # Use numeric value if available, otherwise text
            indicators[name] = numeric_val if numeric_val is not None else text_val
        
        logger.debug(
            f"Cache {'HIT' if indicators else 'MISS'}: "
            f"{symbol} @ {trade_date}, {len(indicators)} indicators"
        )
        
        return indicators
    
    async def get_indicators_bulk(
        self,
        symbol: str,
        from_date: date,
        to_date: date,
        indicator_names: Optional[List[str]] = None
    ) -> Dict[date, Dict[str, any]]:
        """
        Get indicators for date range (bulk query).
        
        Args:
            symbol: Stock symbol
            from_date: Start date
            to_date: End date
            indicator_names: Specific indicators (None = all)
            
        Returns:
            Dict of trade_date -> {indicator_name -> value}
            
        Performance: ~50ms for 100 days
        """
        if indicator_names:
            query = text("""
                SELECT trade_date, indicator_name, value_numeric, value_text
                FROM vni.indicator_cache
                WHERE symbol = :symbol
                  AND trade_date >= :from_date
                  AND trade_date <= :to_date
                  AND indicator_name = ANY(:names)
                  AND (expires_at IS NULL OR expires_at > NOW())
                ORDER BY trade_date, indicator_name
            """)
            params = {
                "symbol": symbol,
                "from_date": from_date,
                "to_date": to_date,
                "names": indicator_names
            }
        else:
            query = text("""
                SELECT trade_date, indicator_name, value_numeric, value_text
                FROM vni.indicator_cache
                WHERE symbol = :symbol
                  AND trade_date >= :from_date
                  AND trade_date <= :to_date
                  AND (expires_at IS NULL OR expires_at > NOW())
                ORDER BY trade_date, indicator_name
            """)
            params = {
                "symbol": symbol,
                "from_date": from_date,
                "to_date": to_date
            }
        
        result = await self.session.execute(query, params)
        rows = result.fetchall()
        
        # Group by date
        data = {}
        for row in rows:
            trade_dt, name, numeric_val, text_val = row
            if trade_dt not in data:
                data[trade_dt] = {}
            data[trade_dt][name] = numeric_val if numeric_val is not None else text_val
        
        logger.debug(
            f"Bulk cache: {symbol}, {len(data)} dates "
            f"from {from_date} to {to_date}"
        )
        
        return data
    
    async def store_indicators(
        self,
        symbol: str,
        trade_date: date,
        indicators: Dict[str, any],
        ttl_minutes: int = DEFAULT_TTL_MINUTES
    ) -> int:
        """
        Store indicators in cache with TTL.
        
        Args:
            symbol: Stock symbol
            trade_date: Trading date
            indicators: Dict of indicator_name -> value
            ttl_minutes: Cache TTL in minutes (0 = never expire)
            
        Returns:
            Number of indicators stored
            
        Performance: ~50ms for 50 indicators (batch upsert)
        """
        if not indicators:
            return 0
        
        expires_at = None
        if ttl_minutes > 0:
            expires_at = datetime.now() + timedelta(minutes=ttl_minutes)
        
        # Build batch records
        records = []
        for name, value in indicators.items():
            # Determine numeric vs text
            numeric_val = None
            text_val = None
            
            if isinstance(value, (int, float, Decimal)):
                numeric_val = Decimal(str(value))
            else:
                text_val = str(value)
            
            records.append({
                "symbol": symbol,
                "trade_date": trade_date,
                "indicator_name": name,
                "value_numeric": numeric_val,
                "value_text": text_val,
                "calculation_version": CALCULATION_VERSION,
                "expires_at": expires_at
            })
        
        # Batch UPSERT
        query = text("""
            INSERT INTO vni.indicator_cache (
                symbol, trade_date, indicator_name, 
                value_numeric, value_text, 
                calculation_version, computed_at, expires_at
            ) VALUES (
                :symbol, :trade_date, :indicator_name,
                :value_numeric, :value_text,
                :calculation_version, NOW(), :expires_at
            )
            ON CONFLICT (symbol, trade_date, indicator_name) DO UPDATE SET
                value_numeric = EXCLUDED.value_numeric,
                value_text = EXCLUDED.value_text,
                calculation_version = EXCLUDED.calculation_version,
                computed_at = NOW(),
                expires_at = EXCLUDED.expires_at
        """)
        
        await self.session.execute(query, records)
        await self.session.commit()
        
        logger.info(
            f"✅ Cached {len(records)} indicators: {symbol} @ {trade_date}, "
            f"TTL={ttl_minutes}min"
        )
        
        return len(records)
    
    async def invalidate_cache(
        self,
        symbol: Optional[str] = None,
        trade_date: Optional[date] = None,
        indicator_names: Optional[List[str]] = None
    ) -> int:
        """
        Invalidate (delete) cache entries.
        
        Args:
            symbol: Symbol to invalidate (None = all symbols)
            trade_date: Date to invalidate (None = all dates)
            indicator_names: Indicators to invalidate (None = all)
            
        Returns:
            Number of entries deleted
            
        Use Cases:
        - Data correction: Invalidate after fixing source data
        - Formula change: Invalidate after updating calculation
        """
        conditions = []
        params = {}
        
        if symbol:
            conditions.append("symbol = :symbol")
            params["symbol"] = symbol
        
        if trade_date:
            conditions.append("trade_date = :date")
            params["date"] = trade_date
        
        if indicator_names:
            conditions.append("indicator_name = ANY(:names)")
            params["names"] = indicator_names
        
        where_clause = " AND ".join(conditions) if conditions else "1=1"
        
        query = text(f"""
            DELETE FROM vni.indicator_cache
            WHERE {where_clause}
        """)
        
        result = await self.session.execute(query, params)
        await self.session.commit()
        
        deleted = result.rowcount
        
        logger.info(
            f"🗑️  Invalidated {deleted} cache entries: "
            f"symbol={symbol}, date={trade_date}"
        )
        
        return deleted
    
    async def cleanup_expired(self) -> int:
        """
        Remove expired cache entries.
        
        Returns:
            Number of entries deleted
            
        Use Case: Scheduled cleanup job (run daily)
        """
        query = text("""
            DELETE FROM vni.indicator_cache
            WHERE expires_at IS NOT NULL 
              AND expires_at < NOW()
        """)
        
        result = await self.session.execute(query)
        await self.session.commit()
        
        deleted = result.rowcount
        
        if deleted > 0:
            logger.info(f"🗑️  Cleaned up {deleted} expired cache entries")
        
        return deleted
    
    async def get_cache_stats(self) -> Dict[str, any]:
        """
        Get cache statistics.
        
        Returns:
            Dict with cache metrics
        """
        query = text("""
            SELECT 
                COUNT(*) as total_entries,
                COUNT(DISTINCT symbol) as total_symbols,
                COUNT(DISTINCT trade_date) as total_dates,
                COUNT(DISTINCT indicator_name) as total_indicators,
                COUNT(CASE WHEN expires_at IS NOT NULL AND expires_at > NOW() THEN 1 END) as active_ttl,
                COUNT(CASE WHEN expires_at IS NOT NULL AND expires_at <= NOW() THEN 1 END) as expired_ttl,
                MIN(trade_date) as oldest_date,
                MAX(trade_date) as newest_date
            FROM vni.indicator_cache
        """)
        
        result = await self.session.execute(query)
        row = result.fetchone()
        
        return {
            "total_entries": row[0],
            "total_symbols": row[1],
            "total_dates": row[2],
            "total_indicators": row[3],
            "active_ttl_entries": row[4],
            "expired_ttl_entries": row[5],
            "oldest_date": row[6],
            "newest_date": row[7]
        }


# ============================================================================
# Factory Function
# ============================================================================

def get_indicator_cache_service(session: AsyncSession) -> IndicatorCacheService:
    """Factory for dependency injection."""
    return IndicatorCacheService(session)
