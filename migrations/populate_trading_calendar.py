#!/usr/bin/env python3
"""
Populate Trading Calendar Table
Generates trading calendar for Vietnam stock market (2015-2030)

Architecture Principles:
1. Config-driven: Uses market_holidays table
2. Idempotent: Safe to run multiple times
3. Auditable: Logs all operations
4. Performance: Batch inserts
"""

import asyncio
import logging
from datetime import date, timedelta
from typing import Set
import os
from dotenv import load_dotenv

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker

# Load environment
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Database connection
DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise ValueError("DATABASE_URL environment variable not set")

# Convert postgres:// to postgresql+asyncpg://
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql+asyncpg://", 1)
elif not DATABASE_URL.startswith("postgresql+asyncpg://"):
    DATABASE_URL = "postgresql+asyncpg://" + DATABASE_URL.split("://", 1)[1]

engine = create_async_engine(DATABASE_URL, echo=False)
async_session_maker = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def load_holidays_from_db(session: AsyncSession) -> Set[date]:
    """Load all holidays from market_holidays table."""
    query = text("SELECT holiday_date FROM vni.market_holidays")
    result = await session.execute(query)
    holidays = {row[0] for row in result.fetchall()}
    logger.info(f"✅ Loaded {len(holidays)} holidays from database")
    return holidays


def is_weekend(d: date) -> bool:
    """Check if date is weekend (Saturday=5, Sunday=6)."""
    return d.weekday() >= 5


async def populate_calendar(
    session: AsyncSession, 
    start_year: int = 2015, 
    end_year: int = 2030
):
    """
    Populate trading calendar for date range.
    
    Args:
        session: Database session
        start_year: Start year (inclusive)
        end_year: End year (inclusive)
    """
    logger.info(f"🔄 Populating trading calendar: {start_year}-{end_year}")
    
    # Load holidays
    holidays = await load_holidays_from_db(session)
    
    # Generate date range
    start_date = date(start_year, 1, 1)
    end_date = date(end_year, 12, 31)
    
    current = start_date
    trading_day_index = 1
    batch = []
    batch_size = 1000
    
    while current <= end_date:
        day_of_week = current.weekday()
        is_wknd = is_weekend(current)
        is_holiday = current in holidays
        is_trading = not (is_wknd or is_holiday)
        
        # Get holiday name if applicable
        holiday_name = None
        if is_holiday:
            query = text(
                "SELECT holiday_name FROM vni.market_holidays WHERE holiday_date = :date"
            )
            result = await session.execute(query, {"date": current})
            row = result.fetchone()
            if row:
                holiday_name = row[0]
        
        # Build record
        record = {
            'trade_date': current,
            'business_day_index': trading_day_index if is_trading else 0,
            'is_trading_day': is_trading,
            'day_of_week': day_of_week,
            'is_weekend': is_wknd,
            'is_holiday': is_holiday,
            'holiday_name': holiday_name,
            'is_special_closure': False,  # Can be updated manually if needed
            'closure_reason': None
        }
        
        batch.append(record)
        
        # Increment business day index only for trading days
        if is_trading:
            trading_day_index += 1
        
        # Batch insert
        if len(batch) >= batch_size:
            await _insert_batch(session, batch)
            batch = []
        
        current += timedelta(days=1)
    
    # Insert remaining
    if batch:
        await _insert_batch(session, batch)
    
    await session.commit()
    
    logger.info(f"✅ Calendar populated: {trading_day_index - 1} trading days")


async def _insert_batch(session: AsyncSession, records: list):
    """Insert batch of calendar records using UPSERT."""
    if not records:
        return
    
    query = text("""
        INSERT INTO vni.trading_calendar (
            trade_date, business_day_index, is_trading_day, day_of_week,
            is_weekend, is_holiday, holiday_name, is_special_closure, closure_reason
        ) VALUES (
            :trade_date, :business_day_index, :is_trading_day, :day_of_week,
            :is_weekend, :is_holiday, :holiday_name, :is_special_closure, :closure_reason
        )
        ON CONFLICT (trade_date) DO UPDATE SET
            business_day_index = EXCLUDED.business_day_index,
            is_trading_day = EXCLUDED.is_trading_day,
            day_of_week = EXCLUDED.day_of_week,
            is_weekend = EXCLUDED.is_weekend,
            is_holiday = EXCLUDED.is_holiday,
            holiday_name = EXCLUDED.holiday_name,
            is_special_closure = EXCLUDED.is_special_closure,
            closure_reason = EXCLUDED.closure_reason,
            updated_at = NOW()
    """)
    
    await session.execute(query, records)
    logger.debug(f"  📦 Inserted batch: {len(records)} records")


async def verify_calendar(session: AsyncSession):
    """Verify calendar data integrity."""
    logger.info("🔍 Verifying calendar integrity...")
    
    # Total records
    query = text("SELECT COUNT(*) FROM vni.trading_calendar")
    result = await session.execute(query)
    total = result.scalar()
    logger.info(f"  📊 Total records: {total:,}")
    
    # Trading days count
    query = text("SELECT COUNT(*) FROM vni.trading_calendar WHERE is_trading_day = TRUE")
    result = await session.execute(query)
    trading_days = result.scalar()
    logger.info(f"  📈 Trading days: {trading_days:,}")
    
    # Weekends count
    query = text("SELECT COUNT(*) FROM vni.trading_calendar WHERE is_weekend = TRUE")
    result = await session.execute(query)
    weekends = result.scalar()
    logger.info(f"  🏖️  Weekends: {weekends:,}")
    
    # Holidays count
    query = text("SELECT COUNT(*) FROM vni.trading_calendar WHERE is_holiday = TRUE")
    result = await session.execute(query)
    holidays = result.scalar()
    logger.info(f"  🎉 Holidays: {holidays:,}")
    
    # Business day index continuity check
    query = text("""
        SELECT COUNT(*) 
        FROM (
            SELECT business_day_index, 
                   LAG(business_day_index) OVER (ORDER BY trade_date) as prev_idx
            FROM vni.trading_calendar 
            WHERE is_trading_day = TRUE
        ) t
        WHERE business_day_index != prev_idx + 1 AND prev_idx IS NOT NULL
    """)
    result = await session.execute(query)
    gaps = result.scalar()
    
    if gaps == 0:
        logger.info(f"  ✅ Business day index: Continuous (no gaps)")
    else:
        logger.warning(f"  ⚠️  Business day index: {gaps} gaps detected")
    
    logger.info("✅ Verification complete")


async def main():
    """Main execution."""
    logger.info("🚀 Starting trading calendar population")
    
    async with async_session_maker() as session:
        try:
            # Populate calendar
            await populate_calendar(session, start_year=2015, end_year=2030)
            
            # Verify
            await verify_calendar(session)
            
            logger.info("✅ SUCCESS: Trading calendar populated")
            
        except Exception as e:
            logger.error(f"❌ ERROR: {e}", exc_info=True)
            await session.rollback()
            raise


if __name__ == "__main__":
    asyncio.run(main())
