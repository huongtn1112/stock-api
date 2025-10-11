"""Trading calendar for Vietnam stock market."""
import logging
from datetime import date, timedelta
from typing import Set

logger = logging.getLogger(__name__)

# Vietnam public holidays (approximate - update yearly)
VIETNAM_HOLIDAYS_2024 = {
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
}

VIETNAM_HOLIDAYS_2025 = {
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
}

# Combine all holidays
VIETNAM_HOLIDAYS = VIETNAM_HOLIDAYS_2024 | VIETNAM_HOLIDAYS_2025


def is_trading_day(d: date) -> bool:
    """
    Check if a date is a trading day in Vietnam.
    
    Trading days are weekdays (Mon-Fri) excluding public holidays.
    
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
    existing_dates: Set[date]
) -> Set[date]:
    """
    Calculate missing trading days.
    
    Args:
        from_date: Start date
        to_date: End date
        existing_dates: Set of dates already in database
        
    Returns:
        Set of missing trading dates
    """
    all_trading_days = generate_trading_days(from_date, to_date)
    missing = all_trading_days - existing_dates
    
    logger.debug(f"Found {len(missing)} missing trading days out of {len(all_trading_days)}")
    return missing
