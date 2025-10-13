#!/usr/bin/env python3
"""
Symbol Validation Script

Validates all symbols in stock_config by attempting to fetch recent data.
Helps identify invalid or delisted symbols before full sync.

Usage:
    python validate_symbols.py [--dry-run] [--max-symbols N] [--days-back N]

Options:
    --dry-run: Only validate, don't update database
    --max-symbols: Limit number of symbols to validate (default: all)
    --days-back: Days to look back for validation (default: 30)
"""

import asyncio
import logging
import argparse
from datetime import date, timedelta
from typing import List, Dict, Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.db import async_session_maker
from app.crud import get_active_symbols, update_symbol_status
from app.services.vnstock_client import fetch_ohlcv
from app.settings import settings

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


async def validate_symbol(symbol: str, days_back: int = 30) -> Dict[str, Any]:
    """
    Validate a single symbol by attempting to fetch recent data.

    Args:
        symbol: Stock symbol to validate
        days_back: Number of days to look back

    Returns:
        Validation result dictionary
    """
    try:
        # Calculate date range (last N days)
        end_date = date.today()
        start_date = end_date - timedelta(days=days_back)

        logger.info(f"Validating {symbol}: fetching data from {start_date} to {end_date}")

        # Try to fetch data
        records = await fetch_ohlcv(symbol, start_date, end_date)

        if records and len(records) > 0:
            # Success - symbol is valid
            logger.info(f"✅ {symbol}: Valid ({len(records)} records found)")
            return {
                "symbol": symbol,
                "status": "valid",
                "records_found": len(records),
                "error": None
            }
        else:
            # No data found
            logger.warning(f"⚠️ {symbol}: No data found")
            return {
                "symbol": symbol,
                "status": "no_data",
                "records_found": 0,
                "error": "No data returned"
            }

    except Exception as e:
        # Error occurred
        error_msg = f"{type(e).__name__}: {str(e)}"
        logger.error(f"❌ {symbol}: {error_msg}")
        return {
            "symbol": symbol,
            "status": "error",
            "records_found": 0,
            "error": error_msg
        }


async def validate_all_symbols(
    max_symbols: int = None,
    days_back: int = 30,
    dry_run: bool = False
) -> Dict[str, Any]:
    """
    Validate all active symbols in stock_config.

    Args:
        max_symbols: Maximum number of symbols to validate (None = all)
        days_back: Days to look back for validation
        dry_run: If True, don't update database

    Returns:
        Summary of validation results
    """
    # Get active symbols
    async with async_session_maker() as session:
        symbols = await get_active_symbols(session)

    if not symbols:
        logger.warning("No active symbols found")
        return {"error": "No active symbols found"}

    # Limit symbols if specified
    if max_symbols:
        symbols = symbols[:max_symbols]
        logger.info(f"Limited to first {max_symbols} symbols")

    logger.info(f"🚀 Starting validation of {len(symbols)} symbols (days_back={days_back}, dry_run={dry_run})")

    # Validate symbols sequentially (safer for rate limiting)
    results = []
    for symbol in symbols:
        result = await validate_symbol(symbol, days_back)
        results.append(result)

        # Small delay to be respectful to the API
        await asyncio.sleep(1)

    # Categorize results
    valid_symbols = [r for r in results if r["status"] == "valid"]
    no_data_symbols = [r for r in results if r["status"] == "no_data"]
    error_symbols = [r for r in results if r["status"] == "error"]

    summary = {
        "total_symbols": len(symbols),
        "valid_count": len(valid_symbols),
        "no_data_count": len(no_data_symbols),
        "error_count": len(error_symbols),
        "valid_symbols": [r["symbol"] for r in valid_symbols],
        "no_data_symbols": [r["symbol"] for r in no_data_symbols],
        "error_symbols": [r["symbol"] for r in error_symbols],
        "dry_run": dry_run
    }

    logger.info("📊 Validation Summary:")
    logger.info(f"   Total: {summary['total_symbols']}")
    logger.info(f"   Valid: {summary['valid_count']}")
    logger.info(f"   No Data: {summary['no_data_count']}")
    logger.info(f"   Errors: {summary['error_count']}")

    # Update database if not dry run
    if not dry_run:
        async with async_session_maker() as session:
            # Disable symbols with errors or no data
            symbols_to_disable = no_data_symbols + error_symbols

            if symbols_to_disable:
                disabled_count = 0
                for result in symbols_to_disable:
                    symbol = result["symbol"]
                    try:
                        await update_symbol_status(session, symbol, is_active=False)
                        logger.info(f"Disabled {symbol}: {result['error'] or 'No data'}")
                        disabled_count += 1
                    except Exception as e:
                        logger.error(f"Failed to disable {symbol}: {e}")

                summary["disabled_count"] = disabled_count
                logger.info(f"✅ Disabled {disabled_count} invalid symbols")
            else:
                summary["disabled_count"] = 0
                logger.info("✅ No symbols needed to be disabled")

    return summary


async def main():
    """Main function with argument parsing."""
    parser = argparse.ArgumentParser(description="Validate stock symbols")
    parser.add_argument("--dry-run", action="store_true", help="Only validate, don't update database")
    parser.add_argument("--max-symbols", type=int, help="Limit number of symbols to validate")
    parser.add_argument("--days-back", type=int, default=30, help="Days to look back for validation (default: 30)")

    args = parser.parse_args()

    try:
        result = await validate_all_symbols(
            max_symbols=args.max_symbols,
            days_back=args.days_back,
            dry_run=args.dry_run
        )

        # Print final summary
        print("\n" + "="*50)
        print("VALIDATION COMPLETE")
        print("="*50)
        print(f"Total symbols checked: {result['total_symbols']}")
        print(f"Valid symbols: {result['valid_count']}")
        print(f"No data symbols: {result['no_data_count']}")
        print(f"Error symbols: {result['error_count']}")

        if not args.dry_run:
            print(f"Symbols disabled: {result.get('disabled_count', 0)}")

        if result['error_symbols']:
            print(f"\nSymbols with errors: {', '.join(result['error_symbols'])}")

    except Exception as e:
        logger.error(f"Validation failed: {e}")
        return 1

    return 0


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    exit(exit_code)