"""Trading calendar for Vietnam stock market."""
import logging
from datetime import date, timedelta
from typing import Set
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import async_session_maker

logger = logging.getLogger(__name__)

# Vietnam public holidays (2020-2030)
VIETNAM_HOLIDAYS = {
    # 2020
    date(2020, 1, 1),   # New Year
    date(2020, 1, 23),  # Tết Eve
    date(2020, 1, 24),  # Tết 1
    date(2020, 1, 25),  # Tết 2
    date(2020, 1, 26),  # Tết 3
    date(2020, 1, 27),  # Tết 4
    date(2020, 1, 28),  # Tết 5
    date(2020, 1, 29),  # Tết 6
    date(2020, 4, 2),   # Giỗ Tổ Hùng Vương
    date(2020, 4, 30),  # 30/4
    date(2020, 5, 1),   # 1/5
    date(2020, 9, 2),   # 2/9
    
    # 2021
    date(2021, 1, 1),   # New Year
    date(2021, 2, 10),  # Tết Eve
    date(2021, 2, 11),  # Tết 1
    date(2021, 2, 12),  # Tết 2
    date(2021, 2, 13),  # Tết 3
    date(2021, 2, 14),  # Tết 4
    date(2021, 2, 15),  # Tết 5
    date(2021, 2, 16),  # Tết 6
    date(2021, 4, 21),  # Giỗ Tổ Hùng Vương
    date(2021, 4, 30),  # 30/4
    date(2021, 5, 1),   # 1/5
    date(2021, 9, 6),   # 2/9
    
    # 2022
    date(2022, 1, 1),   # New Year
    date(2022, 1, 31),  # Tết Eve
    date(2022, 2, 1),   # Tết 1
    date(2022, 2, 2),   # Tết 2
    date(2022, 2, 3),   # Tết 3
    date(2022, 2, 4),   # Tết 4
    date(2022, 2, 5),   # Tết 5
    date(2022, 2, 6),   # Tết 6
    date(2022, 4, 11),  # Giỗ Tổ Hùng Vương
    date(2022, 4, 30),  # 30/4
    date(2022, 5, 1),   # 1/5
    date(2022, 5, 2),   # 3/5 (compensatory)
    date(2022, 9, 1),   # 2/9
    date(2022, 9, 2),   # 3/9 (compensatory)
    
    # 2023
    date(2023, 1, 1),   # New Year
    date(2023, 1, 20),  # Tết Eve
    date(2023, 1, 21),  # Tết 1
    date(2023, 1, 22),  # Tết 2
    date(2023, 1, 23),  # Tết 3
    date(2023, 1, 24),  # Tết 4
    date(2023, 1, 25),  # Tết 5
    date(2023, 1, 26),  # Tết 6
    date(2023, 4, 29),  # Giỗ Tổ Hùng Vương
    date(2023, 4, 30),  # 30/4
    date(2023, 5, 1),   # 1/5
    date(2023, 5, 2),   # 3/5 (compensatory)
    date(2023, 9, 1),   # 2/9
    date(2023, 9, 4),   # 4/9 (compensatory)
    
    # 2024
    date(2024, 1, 1),   # New Year
    date(2024, 2, 8),   # Tết Eve
    date(2024, 2, 9),   # Tết 1
    date(2024, 2, 10),  # Tết 2
    date(2024, 2, 11),  # Tết 3
    date(2024, 2, 12),  # Tết 4
    date(2024, 2, 13),  # Tết 5
    date(2024, 2, 14),  # Tết 6
    date(2024, 4, 18),  # Giỗ Tổ Hùng Vương
    date(2024, 4, 30),  # 30/4
    date(2024, 5, 1),   # 1/5
    date(2024, 9, 2),   # 2/9
    
    # 2025
    date(2025, 1, 1),   # New Year
    date(2025, 1, 27),  # Tết Eve
    date(2025, 1, 28),  # Tết 1
    date(2025, 1, 29),  # Tết 2
    date(2025, 1, 30),  # Tết 3
    date(2025, 1, 31),  # Tết 4
    date(2025, 2, 1),   # Tết 5
    date(2025, 2, 2),   # Tết 6
    date(2025, 4, 17),  # Giỗ Tổ Hùng Vương
    date(2025, 4, 30),  # 30/4
    date(2025, 5, 1),   # 1/5
    date(2025, 9, 2),   # 2/9
    
    # 2026
    date(2026, 1, 1),   # New Year
    date(2026, 2, 16),  # Tết Eve
    date(2026, 2, 17),  # Tết 1
    date(2026, 2, 18),  # Tết 2
    date(2026, 2, 19),  # Tết 3
    date(2026, 2, 20),  # Tết 4
    date(2026, 2, 21),  # Tết 5
    date(2026, 2, 22),  # Tết 6
    date(2026, 4, 6),   # Giỗ Tổ Hùng Vương
    date(2026, 4, 30),  # 30/4
    date(2026, 5, 1),   # 1/5
    date(2026, 9, 7),   # 2/9
    
    # 2027
    date(2027, 1, 1),   # New Year
    date(2027, 2, 4),   # Tết Eve
    date(2027, 2, 5),   # Tết 1
    date(2027, 2, 6),   # Tết 2
    date(2027, 2, 7),   # Tết 3
    date(2027, 2, 8),   # Tết 4
    date(2027, 2, 9),   # Tết 5
    date(2027, 2, 10),  # Tết 6
    date(2027, 4, 26),  # Giỗ Tổ Hùng Vương
    date(2027, 4, 30),  # 30/4
    date(2027, 5, 1),   # 1/5
    date(2027, 9, 6),   # 2/9
    
    # 2028
    date(2028, 1, 1),   # New Year
    date(2028, 1, 25),  # Tết Eve
    date(2028, 1, 26),  # Tết 1
    date(2028, 1, 27),  # Tết 2
    date(2028, 1, 28),  # Tết 3
    date(2028, 1, 29),  # Tết 4
    date(2028, 1, 30),  # Tết 5
    date(2028, 1, 31),  # Tết 6
    date(2028, 4, 14),  # Giỗ Tổ Hùng Vương
    date(2028, 4, 30),  # 30/4
    date(2028, 5, 1),   # 1/5
    date(2028, 9, 4),   # 2/9
    
    # 2029
    date(2029, 1, 1),   # New Year
    date(2029, 2, 12),  # Tết Eve
    date(2029, 2, 13),  # Tết 1
    date(2029, 2, 14),  # Tết 2
    date(2029, 2, 15),  # Tết 3
    date(2029, 2, 16),  # Tết 4
    date(2029, 2, 17),  # Tết 5
    date(2029, 2, 18),  # Tết 6
    date(2029, 4, 3),   # Giỗ Tổ Hùng Vương
    date(2029, 4, 30),  # 30/4
    date(2029, 5, 1),   # 1/5
    date(2029, 9, 3),   # 2/9
    
    # 2030
    date(2030, 1, 1),   # New Year
    date(2030, 2, 1),   # Tết Eve
    date(2030, 2, 2),   # Tết 1
    date(2030, 2, 3),   # Tết 2
    date(2030, 2, 4),   # Tết 3
    date(2030, 2, 5),   # Tết 4
    date(2030, 2, 6),   # Tết 5
    date(2030, 2, 7),   # Tết 6
    date(2030, 4, 22),  # Giỗ Tổ Hùng Vương
    date(2030, 4, 30),  # 30/4
    date(2030, 5, 1),   # 1/5
    date(2030, 9, 2),   # 2/9
}

# Special market closure dates (not holidays but market was closed)
SPECIAL_CLOSURES = {
    # COVID-19 related closures
    date(2020, 3, 30),  # COVID-19 closure
    date(2020, 3, 31),  # COVID-19 closure
    date(2020, 4, 1),   # COVID-19 closure
    date(2020, 4, 2),   # COVID-19 closure
    date(2020, 4, 3),   # COVID-19 closure
    date(2020, 4, 6),   # COVID-19 closure
    date(2020, 4, 7),   # COVID-19 closure
    date(2020, 4, 8),   # COVID-19 closure
    date(2020, 4, 9),   # COVID-19 closure
    
    # Other special closures
    date(2021, 9, 6),   # Mourning period
    date(2022, 11, 2),  # Mourning period
    # Add more as needed
}

# Cache for missing days to avoid repeated DB queries
_MISSING_DAYS_CACHE = None
_CACHE_DATE = None


def _load_missing_days_sync() -> Set[date]:
    """
    Synchronous version to load missing days.
    This is a simplified version that returns empty set if DB is not available.
    """
    global _MISSING_DAYS_CACHE, _CACHE_DATE
    
    today = date.today()
    
    # Use cache for same day queries
    if _CACHE_DATE == today and _MISSING_DAYS_CACHE is not None:
        return _MISSING_DAYS_CACHE
    
    # For now, return hardcoded missing days
    # In production, you might want to load this from DB on startup
    missing_days = {
        # date(2025, 10, 13),  # REMOVED: vnstock has data for this day
        date(2025, 12, 24),  # Christmas Eve
        date(2025, 12, 25),  # Christmas
        date(2025, 12, 31),  # New Year Eve
    }
    
    # Update cache
    _MISSING_DAYS_CACHE = missing_days
    _CACHE_DATE = today
    
    logger.debug(f"Loaded {len(missing_days)} missing days")
    return missing_days


async def get_missing_days() -> Set[date]:
    """
    Async version to get missing days from database.
    """
    return _load_missing_days_sync()


def is_trading_day(d: date) -> bool:
    """
    Check if a date is a trading day in Vietnam.
    
    Trading days are weekdays (Mon-Fri) excluding public holidays, special closures, and configured missing days.
    
    Args:
        d: Date to check
        
    Returns:
        True if trading day, False otherwise
    """
    # Weekend check (Saturday=5, Sunday=6)
    if d.weekday() >= 5:
        return False
    
    # Holiday check
    if d in VIETNAM_HOLIDAYS:
        return False
    
    # Special closure check
    if d in SPECIAL_CLOSURES:
        return False
    
    # Configurable missing days check
    missing_days = _load_missing_days_sync()
    if d in missing_days:
        return False
    
    return True


def generate_trading_days(from_date: date, to_date: date) -> Set[date]:
    """
    Generate all trading days in a date range.
    
    This excludes weekends and Vietnam public holidays.
    
    Args:
        from_date: Start date
        to_date: End date
        
    Returns:
        Set of trading dates
    """
    trading_days = set()
    current = from_date
    
    while current <= to_date:
        if is_trading_day(current):
            trading_days.add(current)
        current += timedelta(days=1)
    
    logger.debug(f"Generated {len(trading_days)} trading days from {from_date} to {to_date}")
    return trading_days


def get_missing_trading_days(
    from_date: date,
    to_date: date,
    existing_dates: Set[date],
    min_date: date = None
) -> Set[date]:
    """
    Calculate missing trading days.
    
    OPTIMIZED: Added min_date to handle stocks not listed yet.
    
    Args:
        from_date: Start date
        to_date: End date
        existing_dates: Set of dates already in database
        min_date: Earliest date to consider (e.g., IPO date)
        
    Returns:
        Set of missing trading dates
    """
    all_trading_days = generate_trading_days(from_date, to_date)
    
    # If min_date provided, only consider dates from min_date onwards
    # This handles stocks that weren't listed before min_date
    if min_date:
        all_trading_days = {d for d in all_trading_days if d >= min_date}
        logger.debug(f"Filtered to {len(all_trading_days)} trading days from {min_date}")
    
    missing = all_trading_days - existing_dates
    
    logger.debug(f"Found {len(missing)} missing trading days out of {len(all_trading_days)}")
    return missing
