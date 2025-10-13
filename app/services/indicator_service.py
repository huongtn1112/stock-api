"""
Indicator Service - Orchestrates indicator calculations.

Architecture Principles:
1. Single Responsibility: Coordinate calculation workflow
2. Separation of Concerns: Service layer separated from calculation logic
3. Config-Driven: Driven by database configuration
4. Stateless: No internal state
5. Logging: Comprehensive audit trail
6. Memory-Efficient: Process in batches, clear memory aggressively
"""

import logging
from datetime import date, datetime, timedelta
from typing import List, Optional, Dict, Any
import asyncio
import pandas as pd
import gc

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.indicator_calculator import calculate_indicators_for_symbol
from app import crud
from app.db import async_session_maker

logger = logging.getLogger(__name__)

# Memory optimization constants
MAX_SYMBOLS_PER_BATCH = 10  # Process 10 symbols at a time (for backdate)
LOOKBACK_DAYS = 100  # Reduced from 150 (sufficient for SMA200)

# ✅ PARALLEL PROCESSING CONFIG for 0.1 CPU, 512 MB RAM
MAX_CONCURRENT_SYMBOLS = 3  # Song song 3 symbols (phù hợp 0.1 CPU)
SEMAPHORE_LIMIT = 3  # Giới hạn concurrent tasks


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
        
        ✅ OPTIMIZED WITH CONTROLLED PARALLELISM for 0.1 CPU, 512MB RAM:
        - Process 3 symbols concurrently (phù hợp 0.1 CPU)
        - Use asyncio.Semaphore to limit concurrent tasks
        - Commit after EACH symbol to free memory
        - Force garbage collection after each batch
        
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
        logger.info(f"⚡ Parallel mode: {MAX_CONCURRENT_SYMBOLS} concurrent symbols")
        
        results = {
            'date': target_date,
            'total_symbols': len(symbols),
            'success': 0,
            'failed': 0,
            'errors': [],
            'details': {}
        }
        
        # ✅ SEMAPHORE: Giới hạn số lượng tasks chạy đồng thời
        semaphore = asyncio.Semaphore(SEMAPHORE_LIMIT)
        
        async def process_symbol_with_limit(symbol: str, idx: int):
            """
            Process one symbol with semaphore control.
            ✅ Each symbol gets its OWN session to avoid concurrent operation conflicts.
            """
            async with semaphore:
                calc_start = datetime.now()
                records = 0
                
                # ✅ CREATE NEW SESSION for this symbol (avoid concurrent operations)
                async with async_session_maker() as symbol_session:
                    try:
                        # Calculate indicators
                        service = IndicatorService(symbol_session)
                        records = await service._calculate_for_symbol_daily(
                            symbol=symbol,
                            target_date=target_date
                        )
                        
                        # ✅ COMMIT immediately
                        try:
                            await symbol_session.commit()
                        except Exception as commit_error:
                            logger.error(f"Commit failed for {symbol}: {commit_error}")
                            try:
                                await symbol_session.rollback()
                            except:
                                pass
                            raise
                        
                        duration = (datetime.now() - calc_start).total_seconds()
                        
                        # Log success (in new transaction)
                        try:
                            await crud.log_indicator_calculation(
                                session=symbol_session,
                                symbol=symbol,
                                calculation_type='daily',
                                from_date=target_date,
                                to_date=target_date,
                                records_calculated=records,
                                duration_seconds=duration,
                                status='success'
                            )
                            await symbol_session.commit()
                        except Exception as log_error:
                            logger.warning(f"Failed to log success for {symbol}: {log_error}")
                            try:
                                await symbol_session.rollback()
                            except:
                                pass
                        
                        logger.info(
                            f"✅ [{idx}/{len(symbols)}] {symbol}: "
                            f"{records} records in {duration:.2f}s"
                        )
                        
                        return {
                            'symbol': symbol,
                            'status': 'success',
                            'records': records,
                            'duration': duration
                        }
                        
                    except Exception as e:
                        error_msg = str(e)[:200]
                        logger.error(f"❌ [{idx}/{len(symbols)}] {symbol}: {error_msg}")
                        
                        # ✅ Safe rollback: only if transaction is active
                        try:
                            await symbol_session.rollback()
                        except Exception as rollback_error:
                            logger.debug(f"Rollback note for {symbol}: {rollback_error}")
                        
                        # Log error (in new transaction)
                        try:
                            await crud.log_indicator_calculation(
                                session=symbol_session,
                                symbol=symbol,
                                calculation_type='daily',
                                from_date=target_date,
                                to_date=target_date,
                                records_calculated=0,
                                duration_seconds=(datetime.now() - calc_start).total_seconds(),
                                status='failed',
                                error_message=error_msg
                            )
                            await symbol_session.commit()
                        except Exception as log_error:
                            logger.warning(f"Failed to log error for {symbol}: {log_error}")
                            try:
                                await symbol_session.rollback()
                            except:
                                pass
                        
                        return {
                            'symbol': symbol,
                            'status': 'failed',
                            'error': error_msg
                        }
                    finally:
                        # ✅ FORCE GC after each symbol
                        gc.collect()
        
        # ✅ PARALLEL EXECUTION: Process all symbols concurrently (with semaphore limit)
        tasks = [
            process_symbol_with_limit(symbol, idx)
            for idx, symbol in enumerate(symbols, 1)
        ]
        
        # Wait for all tasks to complete
        task_results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Aggregate results
        for result in task_results:
            if isinstance(result, Exception):
                results['failed'] += 1
                results['errors'].append(str(result)[:200])
            elif isinstance(result, dict):
                symbol = result['symbol']
                results['details'][symbol] = result
                
                if result['status'] == 'success':
                    results['success'] += 1
                else:
                    results['failed'] += 1
                    if 'error' in result:
                        results['errors'].append(f"{symbol}: {result['error']}")
        
        total_duration = (datetime.now() - start_time).total_seconds()
        results['total_duration'] = total_duration
        
        # ✅ FINAL GC
        gc.collect()
        
        logger.info(
            f"🏁 Daily Indicators Complete: "
            f"{results['success']} success, {results['failed']} failed "
            f"in {total_duration:.2f}s (avg {total_duration/len(symbols):.2f}s/symbol)"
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
        
        MEMORY OPTIMIZED for resource-constrained environments:
        - Process symbols in BATCHES of 10
        - Commit after each batch
        - Force garbage collection between batches
        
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
        logger.info(f"💾 Processing in batches of {MAX_SYMBOLS_PER_BATCH} symbols")
        
        results = {
            'from_date': from_date,
            'to_date': to_date,
            'total_symbols': len(symbols),
            'success': 0,
            'failed': 0,
            'errors': [],
            'details': {}
        }
        
        # Process symbols in BATCHES to reduce memory pressure
        for batch_start in range(0, len(symbols), MAX_SYMBOLS_PER_BATCH):
            batch_end = min(batch_start + MAX_SYMBOLS_PER_BATCH, len(symbols))
            batch_symbols = symbols[batch_start:batch_end]
            batch_num = (batch_start // MAX_SYMBOLS_PER_BATCH) + 1
            total_batches = (len(symbols) + MAX_SYMBOLS_PER_BATCH - 1) // MAX_SYMBOLS_PER_BATCH
            
            logger.info(f"📦 Batch {batch_num}/{total_batches}: {len(batch_symbols)} symbols")
            
            # Process each symbol in batch
            for idx, symbol in enumerate(batch_symbols, 1):
                global_idx = batch_start + idx
                calc_start = datetime.now()
                
                try:
                    # Calculate indicators for this symbol
                    records = await self._calculate_for_symbol_backdate(
                        symbol=symbol,
                        from_date=from_date,
                        to_date=to_date
                    )
                    
                    duration = (datetime.now() - calc_start).total_seconds()
                    
                    # Log success
                    try:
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
                    except Exception as log_error:
                        logger.warning(f"Failed to log success for {symbol}: {log_error}")
                    
                    results['success'] += 1
                    results['details'][symbol] = {
                        'status': 'success',
                        'records': records,
                        'duration': duration
                    }
                    
                    logger.info(
                        f"✅ [{global_idx}/{len(symbols)}] {symbol}: "
                        f"{records} records in {duration:.2f}s"
                    )
                    
                except Exception as e:
                    error_msg = str(e)[:200]
                    logger.error(f"❌ [{global_idx}/{len(symbols)}] {symbol}: {error_msg}")
                    
                    # ✅ Safe rollback: only if transaction is active
                    try:
                        await self.session.rollback()
                    except Exception as rollback_error:
                        logger.debug(f"Rollback note for {symbol}: {rollback_error}")

                    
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
                    except Exception as log_error:
                        logger.warning(f"Failed to log error for {symbol}: {log_error}")
                    
                    results['failed'] += 1
                    results['errors'].append(f"{symbol}: {error_msg}")
                    results['details'][symbol] = {
                        'status': 'failed',
                        'error': error_msg
                    }
            
            # ✅ COMMIT after each batch to free memory
            try:
                await self.session.commit()
                logger.info(f"💾 Batch {batch_num} committed to database")
            except Exception as e:
                logger.error(f"❌ Batch commit failed: {e}")
                try:
                    await self.session.rollback()
                except:
                    pass
            
            # ✅ FORCE garbage collection after batch
            gc.collect()
        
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
        
        MEMORY OPTIMIZED:
        - Reduced lookback from 150 to 100 days (sufficient for SMA200)
        - Clear DataFrame explicitly after use
        - Return early if no data
        
        Daily calculation requires historical data for context (e.g., EMA needs past data).
        We fetch enough historical data, calculate all indicators, then save only the target date.
        
        Args:
            symbol: Stock symbol
            target_date: Date to calculate for
            
        Returns:
            Number of records calculated
        """
        # Fetch historical data (reduced from 150 to 100 days)
        # 100 days is sufficient for SMA200 with some buffer
        lookback_date = target_date - timedelta(days=LOOKBACK_DAYS)
        
        price_data = await crud.get_stock_data_for_indicators(
            session=self.session,
            symbol=symbol,
            from_date=lookback_date,
            to_date=target_date
        )
        
        if not price_data:
            logger.warning(f"⚠️ {symbol}: No price data available for {target_date}")
            return 0
        
        try:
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
            
            record_count = len(rows)
            
            return record_count
            
        finally:
            # ✅ EXPLICIT CLEANUP: Clear DataFrames from memory
            del df, df_indicators, df_target, price_data
            gc.collect()
    
    async def _calculate_for_symbol_backdate(
        self,
        symbol: str,
        from_date: date,
        to_date: date
    ) -> int:
        """
        Calculate indicators for a single symbol for a date range.
        
        MEMORY OPTIMIZED:
        - Reduced lookback from 150 to 100 days
        - Clear DataFrame explicitly after use
        
        For backdate, we need even more historical data to calculate indicators properly.
        
        Args:
            symbol: Stock symbol
            from_date: Start date
            to_date: End date
            
        Returns:
            Number of records calculated
        """
        # Fetch historical data with extra lookback for context (reduced to 100 days)
        lookback_date = from_date - timedelta(days=LOOKBACK_DAYS)
        
        price_data = await crud.get_stock_data_for_indicators(
            session=self.session,
            symbol=symbol,
            from_date=lookback_date,
            to_date=to_date
        )
        
        if not price_data:
            logger.warning(f"⚠️ {symbol}: No price data available")
            return 0
        
        try:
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
            
            record_count = len(rows)
            
            return record_count
            
        finally:
            # ✅ EXPLICIT CLEANUP: Clear DataFrames from memory
            del df, df_indicators, df_target, price_data
            gc.collect()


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
