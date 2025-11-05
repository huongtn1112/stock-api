"""
Indicator Service V2 - Optimized storage using normalized schema.

This service calculates indicators and stores them in the optimized
indicator_values_v2 table with integer foreign keys for better performance.
"""

import logging
from datetime import date, datetime, timedelta
from typing import List, Dict, Any, Optional
from decimal import Decimal
import decimal

import numpy as np
import pandas as pd
from sqlalchemy import select, delete, and_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.dialects.postgresql import insert

from app.models_v2 import DimSymbol, IndicatorConfigV2, IndicatorValueV2
from app.services.indicator_calculator import IndicatorCalculator
from app import crud

logger = logging.getLogger(__name__)


class IndicatorServiceV2:
    """Service for calculating and storing indicators in optimized V2 schema."""
    
    @staticmethod
    async def get_or_create_symbol_id(session: AsyncSession, symbol_code: str) -> int:
        """
        Get symbol_id from dim_symbols, create if not exists.
        
        Args:
            session: Database session
            symbol_code: Stock symbol (e.g., 'VCB')
            
        Returns:
            symbol_id (int)
        """
        # Try to get existing symbol
        stmt = select(DimSymbol.symbol_id).where(DimSymbol.symbol_code == symbol_code)
        result = await session.execute(stmt)
        symbol_id = result.scalar_one_or_none()
        
        if symbol_id is not None:
            return symbol_id
        
        # Create new symbol
        new_symbol = DimSymbol(
            symbol_code=symbol_code,
            is_active=True
        )
        session.add(new_symbol)
        await session.flush()
        
        logger.info(f"Created new symbol: {symbol_code} (ID: {new_symbol.symbol_id})")
        return new_symbol.symbol_id
    
    @staticmethod
    async def get_indicator_mapping(session: AsyncSession) -> Dict[str, int]:
        """
        Get mapping of indicator_code -> indicator_id.
        
        Returns:
            Dict[indicator_code, indicator_id]
        """
        stmt = select(
            IndicatorConfigV2.indicator_code,
            IndicatorConfigV2.indicator_id
        ).where(IndicatorConfigV2.is_active == True)
        
        result = await session.execute(stmt)
        rows = result.fetchall()
        
        mapping = {code: id for code, id in rows}
        logger.debug(f"Loaded {len(mapping)} active indicators")
        
        return mapping
    
    @staticmethod
    async def calculate_and_store_v2(
        session: AsyncSession,
        symbol: str,
        target_date: Optional[date] = None,
        upsert: bool = True
    ) -> Dict[str, Any]:
        """
        Calculate indicators for a symbol and store in V2 schema.
        
        Args:
            session: Database session
            symbol: Stock symbol
            target_date: Date to calculate for (default: today)
            upsert: If True, use UPSERT (INSERT ON CONFLICT UPDATE)
                   If False, delete existing and insert new
            
        Returns:
            Dict with calculation results
        """
        start_time = datetime.now()
        
        if target_date is None:
            target_date = date.today()
        
        try:
            # 1. Get symbol_id
            symbol_id = await IndicatorServiceV2.get_or_create_symbol_id(session, symbol)
            
            # 2. Get indicator mapping
            indicator_mapping = await IndicatorServiceV2.get_indicator_mapping(session)
            
            if not indicator_mapping:
                raise ValueError("No active indicators found in indicator_config_v2")
            
            # 3. Get stock data for calculation
            calculator = IndicatorCalculator()
            stock_data = await crud.get_stock_data_range(
                session=session,
                symbol=symbol,
                from_date=target_date - timedelta(days=365),  # 1 year lookback
                to_date=target_date
            )
            
            if not stock_data:
                logger.warning(f"No stock data found for {symbol} up to {target_date}")
                return {
                    "symbol": symbol,
                    "date": target_date,
                    "status": "failed",
                    "reason": "no_stock_data",
                    "indicators_calculated": 0
                }
            
            # Convert to DataFrame for calculator
            import pandas as pd
            df = pd.DataFrame(stock_data)
            df['date'] = pd.to_datetime(df['date'])
            # Don't set index - calculator needs 'date' column
            
            # 4. Calculate indicators
            indicators_df = calculator.calculate_all(df, symbol)
            
            if indicators_df.empty:
                logger.warning(f"No indicators calculated for {symbol} on {target_date}")
                return {
                    "symbol": symbol,
                    "date": target_date,
                    "status": "failed",
                    "reason": "calculation_failed",
                    "indicators_calculated": 0
                }
            
            # 5. Get indicator values for target date
            # Filter by date (datetime comparison)
            target_date_dt = pd.Timestamp(target_date)
            indicator_row = indicators_df[indicators_df['date'] == target_date_dt]
            
            if indicator_row.empty:
                logger.warning(f"Target date {target_date} not in calculated indicators")
                return {
                    "symbol": symbol,
                    "date": target_date,
                    "status": "failed",
                    "reason": "date_not_in_results",
                    "indicators_calculated": 0
                }
            
            # Get the first (and only) row
            indicator_row = indicator_row.iloc[0]
            
            # 6. Prepare insert data (only non-NULL values)
            insert_data = []
            calculated_at = datetime.utcnow()
            
            for indicator_code, value in indicator_row.items():
                # Skip date and symbol columns
                if indicator_code in ['date', 'symbol']:
                    continue
                    
                # Skip if indicator not in config
                if indicator_code not in indicator_mapping:
                    logger.debug(f"Skipping {indicator_code} - not in config")
                    continue
                
                # Skip NULL/NaN values with better pandas check
                if pd.isna(value) or value is None:
                    continue
                
                # Skip infinite values
                if isinstance(value, (float, int)) and not np.isfinite(value):
                    continue
                
                indicator_id = indicator_mapping[indicator_code]
                
                try:
                    decimal_value = Decimal(str(float(value)))
                except (ValueError, decimal.InvalidOperation):
                    logger.debug(f"Skipping {indicator_code}={value} - invalid decimal")
                    continue
                
                insert_data.append({
                    "symbol_id": symbol_id,
                    "indicator_id": indicator_id,
                    "date": target_date,
                    "value_numeric": decimal_value,
                    "calculated_at": calculated_at
                })
            
            if not insert_data:
                logger.warning(f"No valid indicator values to insert for {symbol}")
                return {
                    "symbol": symbol,
                    "date": target_date,
                    "status": "failed",
                    "reason": "no_valid_values",
                    "indicators_calculated": 0
                }
            
            # 7. Insert into database
            if upsert:
                # UPSERT - safer for re-runs
                stmt = insert(IndicatorValueV2).values(insert_data)
                stmt = stmt.on_conflict_do_update(
                    index_elements=["symbol_id", "indicator_id", "date"],
                    set_={
                        "value_numeric": stmt.excluded.value_numeric,
                        "calculated_at": stmt.excluded.calculated_at
                    }
                )
                await session.execute(stmt)
            else:
                # Delete existing + insert (for backdate)
                delete_stmt = delete(IndicatorValueV2).where(
                    and_(
                        IndicatorValueV2.symbol_id == symbol_id,
                        IndicatorValueV2.date == target_date
                    )
                )
                await session.execute(delete_stmt)
                
                # Bulk insert
                session.add_all([IndicatorValueV2(**data) for data in insert_data])
            
            await session.commit()
            
            duration = (datetime.now() - start_time).total_seconds()
            
            logger.info(
                f"✅ Stored {len(insert_data)} indicators for {symbol} on {target_date} "
                f"(V2 schema, {duration:.2f}s)"
            )
            
            return {
                "symbol": symbol,
                "date": target_date,
                "status": "success",
                "indicators_calculated": len(insert_data),
                "duration_seconds": duration,
                "storage": "v2_optimized"
            }
            
        except Exception as e:
            await session.rollback()
            logger.error(f"Failed to calculate indicators V2 for {symbol}: {e}", exc_info=True)
            return {
                "symbol": symbol,
                "date": target_date,
                "status": "error",
                "error": str(e),
                "indicators_calculated": 0
            }
    
    @staticmethod
    async def calculate_daily_batch_v2(
        session: AsyncSession,
        symbols: Optional[List[str]] = None,
        target_date: Optional[date] = None
    ) -> Dict[str, Any]:
        """
        Calculate indicators for multiple symbols (daily batch).
        
        Args:
            session: Database session
            symbols: List of symbols (default: all active)
            target_date: Date to calculate (default: today)
            
        Returns:
            Dict with batch results
        """
        start_time = datetime.now()
        
        if target_date is None:
            target_date = date.today()
        
        # Get symbols
        if symbols is None:
            symbols = await crud.get_active_symbols(session)
        
        logger.info(f"📊 Starting daily batch V2 for {len(symbols)} symbols on {target_date}")
        
        results = []
        success_count = 0
        failed_count = 0
        
        for symbol in symbols:
            result = await IndicatorServiceV2.calculate_and_store_v2(
                session=session,
                symbol=symbol,
                target_date=target_date,
                upsert=True  # Daily mode uses UPSERT
            )
            
            results.append(result)
            
            if result["status"] == "success":
                success_count += 1
            else:
                failed_count += 1
        
        duration = (datetime.now() - start_time).total_seconds()
        
        logger.info(
            f"✅ Daily batch V2 completed: "
            f"{success_count} success, {failed_count} failed, "
            f"{duration:.1f}s total"
        )
        
        return {
            "date": target_date,
            "total_symbols": len(symbols),
            "success": success_count,
            "failed": failed_count,
            "duration_seconds": duration,
            "storage": "v2_optimized",
            "results": results
        }
    
    @staticmethod
    async def backdate_batch_v2(
        session: AsyncSession,
        symbols: Optional[List[str]] = None,
        from_date: Optional[date] = None,
        to_date: Optional[date] = None,
        lookback_days: int = 1095
    ) -> Dict[str, Any]:
        """
        Backdate indicators for multiple symbols and date range.
        
        Args:
            session: Database session
            symbols: List of symbols (default: all active)
            from_date: Start date (auto-calculated if None)
            to_date: End date (default: today)
            lookback_days: Days to look back if from_date is None
            
        Returns:
            Dict with backdate results
        """
        start_time = datetime.now()
        
        if to_date is None:
            to_date = date.today()
        
        if from_date is None:
            from_date = to_date - timedelta(days=lookback_days)
        
        # Get symbols
        if symbols is None:
            symbols = await crud.get_active_symbols(session)
        
        logger.info(
            f"🔄 Starting backdate V2: {len(symbols)} symbols, "
            f"{from_date} to {to_date} ({(to_date - from_date).days} days)"
        )
        
        # Generate date range (trading days only)
        trading_days = await crud.get_trading_days(session, from_date, to_date)
        
        logger.info(f"Found {len(trading_days)} trading days in range")
        
        results = []
        success_count = 0
        failed_count = 0
        
        for symbol in symbols:
            for target_date in trading_days:
                result = await IndicatorServiceV2.calculate_and_store_v2(
                    session=session,
                    symbol=symbol,
                    target_date=target_date,
                    upsert=False  # Backdate mode: delete + insert
                )
                
                results.append(result)
                
                if result["status"] == "success":
                    success_count += 1
                else:
                    failed_count += 1
        
        duration = (datetime.now() - start_time).total_seconds()
        duration_min = duration / 60
        
        logger.info(
            f"✅ Backdate V2 completed: "
            f"{success_count} success, {failed_count} failed, "
            f"{duration_min:.1f} minutes total"
        )
        
        return {
            "from_date": from_date,
            "to_date": to_date,
            "total_symbols": len(symbols),
            "total_days": len(trading_days),
            "success": success_count,
            "failed": failed_count,
            "duration_seconds": duration,
            "storage": "v2_optimized",
            "results": results
        }


# Singleton instance
indicator_service_v2 = IndicatorServiceV2()
