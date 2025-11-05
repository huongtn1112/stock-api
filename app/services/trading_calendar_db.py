"""
Enhanced Trading Calendar Service - Database-backed version

Architecture Principles:
1. Single Responsibility: Trading day calculations only
2. Config-Driven: Holidays from database, not hardcoded
3. Stateless: All data from DB (no in-memory cache)
4. Performance: Indexed queries < 10ms
5. Idempotent: Same input = same output

Replaces: app/services/trading_calendar.py (hardcoded version)
"""

import logging
from datetime import date, timedelta
from typing import Set, List, Optional
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


class TradingCalendarService:
    """
    Database-backed trading calendar service.
    
    Provides:
    - is_trading_day(date) -> bool
    - get_trading_days(from, to) -> Set[date]
    - get_missing_trading_days(from, to, existing) -> Set[date]
    - next_trading_day(date) -> date
    - prev_trading_day(date) -> date
    """
    
    def __init__(self, session: AsyncSession):
        """
        Initialize service with database session.
        
        Args:
            session: Async SQLAlchemy session
        """
        self.session = session
    
    async def is_trading_day(self, check_date: date) -> bool:
        """
        Check if given date is a trading day.
        
        Args:
            check_date: Date to check
            
        Returns:
            True if trading day, False otherwise
            
        Performance: ~5ms (indexed query)
        """
        query = text("""
            SELECT is_trading_day 
            FROM vni.trading_calendar 
            WHERE trade_date = :date
        """)
        
        result = await self.session.execute(query, {"date": check_date})
        row = result.fetchone()
        
        if row is None:
            # Date not in calendar - assume non-trading day
            logger.warning(f"Date {check_date} not in trading calendar")
            return False
        
        return row[0]
    
    async def get_trading_days(
        self, 
        from_date: date, 
        to_date: date
    ) -> Set[date]:
        """
        Get all trading days in date range.
        
        Args:
            from_date: Start date (inclusive)
            to_date: End date (inclusive)
            
        Returns:
            Set of trading dates
            
        Performance: ~20ms for 1-year range
        """
        query = text("""
            SELECT trade_date 
            FROM vni.trading_calendar 
            WHERE trade_date >= :from_date 
              AND trade_date <= :to_date
              AND is_trading_day = TRUE
            ORDER BY trade_date
        """)
        
        result = await self.session.execute(
            query, 
            {"from_date": from_date, "to_date": to_date}
        )
        
        trading_days = {row[0] for row in result.fetchall()}
        
        logger.debug(
            f"Found {len(trading_days)} trading days "
            f"from {from_date} to {to_date}"
        )
        
        return trading_days
    
    async def get_missing_trading_days(
        self,
        from_date: date,
        to_date: date,
        existing_dates: Set[date],
        min_date: Optional[date] = None
    ) -> Set[date]:
        """
        Calculate missing trading days.
        
        Args:
            from_date: Start date
            to_date: End date
            existing_dates: Dates already in database
            min_date: Earliest date to consider (e.g., IPO date)
            
        Returns:
            Set of missing trading dates
            
        Use Case: Find which dates need data sync
        """
        all_trading_days = await self.get_trading_days(from_date, to_date)
        
        # Filter by min_date if provided (handles stocks not listed yet)
        if min_date:
            all_trading_days = {d for d in all_trading_days if d >= min_date}
            logger.debug(
                f"Filtered to {len(all_trading_days)} trading days from {min_date}"
            )
        
        missing = all_trading_days - existing_dates
        
        logger.debug(
            f"Found {len(missing)} missing trading days "
            f"out of {len(all_trading_days)}"
        )
        
        return missing
    
    async def next_trading_day(self, from_date: date) -> Optional[date]:
        """
        Get next trading day after given date.
        
        Args:
            from_date: Reference date
            
        Returns:
            Next trading day or None if not found
            
        Performance: ~5ms (indexed query)
        """
        query = text("""
            SELECT trade_date 
            FROM vni.trading_calendar 
            WHERE trade_date > :from_date 
              AND is_trading_day = TRUE 
            ORDER BY trade_date ASC 
            LIMIT 1
        """)
        
        result = await self.session.execute(query, {"from_date": from_date})
        row = result.fetchone()
        
        return row[0] if row else None
    
    async def prev_trading_day(self, from_date: date) -> Optional[date]:
        """
        Get previous trading day before given date.
        
        Args:
            from_date: Reference date
            
        Returns:
            Previous trading day or None if not found
            
        Performance: ~5ms (indexed query)
        """
        query = text("""
            SELECT trade_date 
            FROM vni.trading_calendar 
            WHERE trade_date < :from_date 
              AND is_trading_day = TRUE 
            ORDER BY trade_date DESC 
            LIMIT 1
        """)
        
        result = await self.session.execute(query, {"from_date": from_date})
        row = result.fetchone()
        
        return row[0] if row else None
    
    async def get_business_day_index(self, trade_date: date) -> Optional[int]:
        """
        Get business day index for given date.
        
        Args:
            trade_date: Trading date
            
        Returns:
            Business day index or None if not a trading day
            
        Use Case: Calculate lookback periods in trading days
        Example: Get data for "last 100 trading days"
        """
        query = text("""
            SELECT business_day_index 
            FROM vni.trading_calendar 
            WHERE trade_date = :date 
              AND is_trading_day = TRUE
        """)
        
        result = await self.session.execute(query, {"date": trade_date})
        row = result.fetchone()
        
        return row[0] if row else None
    
    async def get_date_by_business_day_index(
        self, 
        index: int
    ) -> Optional[date]:
        """
        Get date for given business day index.
        
        Args:
            index: Business day index
            
        Returns:
            Trading date or None if not found
        """
        query = text("""
            SELECT trade_date 
            FROM vni.trading_calendar 
            WHERE business_day_index = :index
        """)
        
        result = await self.session.execute(query, {"index": index})
        row = result.fetchone()
        
        return row[0] if row else None
    
    async def get_last_n_trading_days(
        self, 
        from_date: date, 
        n: int
    ) -> List[date]:
        """
        Get last N trading days before or on given date.
        
        Args:
            from_date: Reference date
            n: Number of trading days
            
        Returns:
            List of trading dates (newest first)
            
        Use Case: "Get last 100 trading days of data"
        Performance: ~10ms (indexed query)
        """
        query = text("""
            SELECT trade_date 
            FROM vni.trading_calendar 
            WHERE trade_date <= :from_date 
              AND is_trading_day = TRUE 
            ORDER BY trade_date DESC 
            LIMIT :n
        """)
        
        result = await self.session.execute(
            query, 
            {"from_date": from_date, "n": n}
        )
        
        return [row[0] for row in result.fetchall()]


# ============================================================================
# Factory Function (Dependency Injection)
# ============================================================================

def get_trading_calendar_service(session: AsyncSession) -> TradingCalendarService:
    """
    Factory function for dependency injection.
    
    Usage:
        async with async_session_maker() as session:
            calendar = get_trading_calendar_service(session)
            is_trading = await calendar.is_trading_day(date.today())
    """
    return TradingCalendarService(session)
