"""
Indicator Service - Orchestrates indicator calculations.

Architecture Principles:
1. Single Responsibility: Coordinate calculation workflow
2. Separation of Concerns: Service layer separated from calculation logic
3. Config-Driven: Driven by database configuration
4. Stateless: No internal state
5. Logging: Comprehensive audit trail
"""

import logging
from datetime import date, datetime, timedelta
from typing import List, Optional, Dict, Any
import asyncio
import pandas as pd

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.indicator_calculator import calculate_indicators_for_symbol
from app import crud

logger = logging.getLogger(__name__)


class IndicatorService:
    """
    Service for calculating and storing technical indicators.
    
    Principles:
    - Orchestration layer (not calculation layer)
    - Transaction management
    - Error handling and logging
    - Performance monitoring
    """
    
    def __init__(self, session: AsyncSession):
        """
        Initialize service with database session.
        
        Args:
            session: Async database session
        """
        self.session = session
    
    async def calculate_daily_indicators(
        self,
        symbols: Optional[List[str]] = None,
        target_date: Optional[date] = None
    ) -> Dict[str, Any]:
        """
        Calculate indicators for today (or specified date) for all/selected symbols.
        
        This is the DAILY APPEND operation - calculates only for the target date.
        Uses UPSERT so it's safe to re-run.
        
        Args:
            symbols: List of symbols to calculate (None = all active symbols)
            target_date: Date to calculate for (None = today)
            
        Returns:
            Summary dictionary with results
        """
        start_time = datetime.now()
        target_date = target_date or date.today()
        
        # Get symbols to process
        if symbols is None:
            symbols = await crud.get_active_symbols(self.session)
        
        logger.info(f"📊 Daily Indicators: Processing {len(symbols)} symbols for {target_date}")
        
        results = {
            'date': target_date,
            'total_symbols': len(symbols),
            'success': 0,
            'failed': 0,
            'errors': [],
            'details': {}
        }
        
        # Process each symbol
        for symbol in symbols:
            try:
                calc_start = datetime.now()
                
                # Calculate indicators for this symbol
                records = await self._calculate_for_symbol_daily(
                    symbol=symbol,
                    target_date=target_date
                )
                
                duration = (datetime.now() - calc_start).total_seconds()
                
                # Log success
                await crud.log_indicator_calculation(
                    session=self.session,
                    symbol=symbol,
                    calculation_type='daily',
                    from_date=target_date,
                    to_date=target_date,
                    records_calculated=records,
                    duration_seconds=duration,
                    status='success'
                )
                
                results['success'] += 1
                results['details'][symbol] = {
                    'status': 'success',
                    'records': records,
                    'duration': duration
                }
                
                logger.info(f"✅ {symbol}: {records} records in {duration:.2f}s")
                
            except Exception as e:
                error_msg = str(e)
                logger.error(f"❌ {symbol}: {error_msg}", exc_info=True)
                
                # Log failure
                try:
                    await crud.log_indicator_calculation(
                        session=self.session,
                        symbol=symbol,
                        calculation_type='daily',
                        from_date=target_date,
                        to_date=target_date,
                        records_calculated=0,
                        duration_seconds=(datetime.now() - calc_start).total_seconds(),
                        status='failed',
                        error_message=error_msg
                    )
                except:
                    pass
                
                results['failed'] += 1
                results['errors'].append(f"{symbol}: {error_msg}")
                results['details'][symbol] = {
                    'status': 'failed',
                    'error': error_msg
                }
        
        total_duration = (datetime.now() - start_time).total_seconds()
        results['total_duration'] = total_duration
        
        logger.info(
            f"🏁 Daily Indicators Complete: "
            f"{results['success']} success, {results['failed']} failed "
            f"in {total_duration:.2f}s"
        )
        
        return results
    
    async def backdate_indicators(
        self,
        symbols: Optional[List[str]] = None,
        from_date: Optional[date] = None,
        to_date: Optional[date] = None,
        lookback_days: int = 365
    ) -> Dict[str, Any]:
        """
        Recalculate indicators for a date range (BACKDATE operation).
        
        This OVERWRITES existing data in the date range.
        Useful for:
        - Initial bulk calculation
        - Fixing calculation errors
        - Recalculating after parameter changes
        
        Args:
            symbols: List of symbols (None = all active)
            from_date: Start date (None = auto-calculate)
            to_date: End date (None = today)
            lookback_days: Days to look back if from_date is None
            
        Returns:
            Summary dictionary with results
        """
        start_time = datetime.now()
        
        # Set date range
        to_date = to_date or date.today()
        from_date = from_date or (to_date - timedelta(days=lookback_days))
        
        # Get symbols to process
        if symbols is None:
            symbols = await crud.get_active_symbols(self.session)
        
        logger.info(
            f"🔄 Backdate Indicators: {len(symbols)} symbols "
            f"from {from_date} to {to_date}"
        )
        
        results = {
            'from_date': from_date,
            'to_date': to_date,
            'total_symbols': len(symbols),
            'success': 0,
            'failed': 0,
            'errors': [],
            'details': {}
        }
        
        # Process each symbol
        for symbol in symbols:
            try:
                calc_start = datetime.now()
                
                # Calculate indicators for this symbol
                records = await self._calculate_for_symbol_backdate(
                    symbol=symbol,
                    from_date=from_date,
                    to_date=to_date
                )
                
                duration = (datetime.now() - calc_start).total_seconds()
                
                # Log success
                await crud.log_indicator_calculation(
                    session=self.session,
                    symbol=symbol,
                    calculation_type='backdate',
                    from_date=from_date,
                    to_date=to_date,
                    records_calculated=records,
                    duration_seconds=duration,
                    status='success'
                )
                
                results['success'] += 1
                results['details'][symbol] = {
                    'status': 'success',
                    'records': records,
                    'duration': duration
                }
                
                logger.info(f"✅ {symbol}: {records} records in {duration:.2f}s")
                
            except Exception as e:
                error_msg = str(e)
                logger.error(f"❌ {symbol}: {error_msg}", exc_info=True)
                
                # Log failure
                try:
                    await crud.log_indicator_calculation(
                        session=self.session,
                        symbol=symbol,
                        calculation_type='backdate',
                        from_date=from_date,
                        to_date=to_date,
                        records_calculated=0,
                        duration_seconds=(datetime.now() - calc_start).total_seconds(),
                        status='failed',
                        error_message=error_msg
                    )
                except:
                    pass
                
                results['failed'] += 1
                results['errors'].append(f"{symbol}: {error_msg}")
                results['details'][symbol] = {
                    'status': 'failed',
                    'error': error_msg
                }
        
        total_duration = (datetime.now() - start_time).total_seconds()
        results['total_duration'] = total_duration
        
        logger.info(
            f"🏁 Backdate Complete: "
            f"{results['success']} success, {results['failed']} failed "
            f"in {total_duration:.2f}s"
        )
        
        return results
    
    async def _calculate_for_symbol_daily(
        self,
        symbol: str,
        target_date: date
    ) -> int:
        """
        Calculate indicators for a single symbol for a specific date.
        
        Daily calculation requires historical data for context (e.g., EMA needs past data).
        We fetch enough historical data, calculate all indicators, then save only the target date.
        
        Args:
            symbol: Stock symbol
            target_date: Date to calculate for
            
        Returns:
            Number of records calculated
        """
        # Fetch historical data (need context for technical indicators)
        # Most indicators need max 100 days lookback
        lookback_date = target_date - timedelta(days=150)
        
        price_data = await crud.get_stock_data_for_indicators(
            session=self.session,
            symbol=symbol,
            from_date=lookback_date,
            to_date=target_date
        )
        
        if not price_data:
            logger.warning(f"⚠️ {symbol}: No price data available for {target_date}")
            return 0
        
        # Convert to DataFrame
        df = pd.DataFrame(price_data)
        
        # Ensure date column is datetime
        if 'date' in df.columns:
            df['date'] = pd.to_datetime(df['date'])
        
        # Calculate all indicators
        df_indicators = calculate_indicators_for_symbol(symbol, df)
        
        # Filter to only target date
        target_datetime = datetime.combine(target_date, datetime.min.time())
        df_target = df_indicators[df_indicators['date'] == target_datetime]
        
        if df_target.empty:
            logger.warning(f"⚠️ {symbol}: No data for target date {target_date}")
            return 0
        
        # Convert to list of dicts
        rows = df_target.to_dict('records')
        
        # Upsert to database
        await crud.bulk_upsert_indicators(self.session, rows)
        
        return len(rows)
    
    async def _calculate_for_symbol_backdate(
        self,
        symbol: str,
        from_date: date,
        to_date: date
    ) -> int:
        """
        Calculate indicators for a single symbol for a date range.
        
        For backdate, we need even more historical data to calculate indicators properly.
        
        Args:
            symbol: Stock symbol
            from_date: Start date
            to_date: End date
            
        Returns:
            Number of records calculated
        """
        # Fetch historical data with extra lookback for context
        lookback_date = from_date - timedelta(days=150)
        
        price_data = await crud.get_stock_data_for_indicators(
            session=self.session,
            symbol=symbol,
            from_date=lookback_date,
            to_date=to_date
        )
        
        if not price_data:
            logger.warning(f"⚠️ {symbol}: No price data available")
            return 0
        
        # Convert to DataFrame
        df = pd.DataFrame(price_data)
        
        # Ensure date column is datetime
        if 'date' in df.columns:
            df['date'] = pd.to_datetime(df['date'])
        
        # Calculate all indicators
        df_indicators = calculate_indicators_for_symbol(symbol, df)
        
        # Filter to target date range
        from_datetime = datetime.combine(from_date, datetime.min.time())
        to_datetime = datetime.combine(to_date, datetime.max.time())
        
        df_target = df_indicators[
            (df_indicators['date'] >= from_datetime) &
            (df_indicators['date'] <= to_datetime)
        ]
        
        if df_target.empty:
            logger.warning(f"⚠️ {symbol}: No data in target range")
            return 0
        
        # Convert to list of dicts
        rows = df_target.to_dict('records')
        
        # Upsert to database (overwrites existing data)
        await crud.bulk_upsert_indicators(self.session, rows)
        
        return len(rows)


# ============================================================================
# PUBLIC API FUNCTIONS
# ============================================================================


async def calculate_daily_indicators(
    session: AsyncSession,
    symbols: Optional[List[str]] = None,
    target_date: Optional[date] = None
) -> Dict[str, Any]:
    """
    Public API: Calculate daily indicators.
    
    Args:
        session: Database session
        symbols: Optional list of symbols (None = all active)
        target_date: Optional target date (None = today)
        
    Returns:
        Results summary
    """
    service = IndicatorService(session)
    return await service.calculate_daily_indicators(symbols, target_date)


async def backdate_indicators(
    session: AsyncSession,
    symbols: Optional[List[str]] = None,
    from_date: Optional[date] = None,
    to_date: Optional[date] = None,
    lookback_days: int = 365
) -> Dict[str, Any]:
    """
    Public API: Backdate indicators.
    
    Args:
        session: Database session
        symbols: Optional list of symbols (None = all active)
        from_date: Optional start date
        to_date: Optional end date
        lookback_days: Lookback days if from_date not specified
        
    Returns:
        Results summary
    """
    service = IndicatorService(session)
    return await service.backdate_indicators(
        symbols, from_date, to_date, lookback_days
    )
