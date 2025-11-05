#!/usr/bin/env python3
"""
🔍 Missing Data Checker Script
===============================

Tuân thủ nguyên tắc vàng:
1. Đơn nhiệm: Chỉ check missing data
2. Tách logic/IO: Riêng logic analyze và output
3. Config-driven: Dùng settings
4. Stateless: Mỗi lần chạy độc lập
5. Reproducible: Kết quả nhất quán
6. Logging chuẩn: Structured logging
7. Clean code: Type hints, docstrings

Purpose:
    Kiểm tra và báo cáo dữ liệu bị thiếu trong database.
    Phân tích theo symbol, thời gian, và mức độ nghiêm trọng.

Usage:
    python scripts/check_missing_data.py --days 90
    python scripts/check_missing_data.py --symbols ACB,VCB --output json
"""

import asyncio
import sys
import logging
import argparse
from datetime import date, datetime, timedelta
from typing import Dict, List, Set, Any, Optional, Tuple
from pathlib import Path
from collections import defaultdict
import json

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy import select, func, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import async_session_maker
from app.models import StockConfig, StockData
from app.services.trading_calendar import generate_trading_days, is_trading_day
from app.settings import settings

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class MissingDataAnalyzer:
    """
    Analyzer để phát hiện và phân loại missing data.
    
    Tuân thủ nguyên tắc:
    - Single Responsibility: Chỉ analyze missing data
    - Stateless: Không lưu state giữa các lần chạy
    - Type-safe: Đầy đủ type hints
    """
    
    def __init__(self, session: AsyncSession):
        """
        Initialize analyzer.
        
        Args:
            session: Database session
        """
        self.session = session
        self.results: Dict[str, Any] = {}
    
    async def get_active_symbols(self) -> List[str]:
        """
        Lấy danh sách symbols đang active.
        
        Returns:
            List of active symbols
        """
        stmt = select(StockConfig.symbol).where(StockConfig.is_active == True)
        result = await self.session.execute(stmt)
        symbols = result.scalars().all()
        return list(symbols)
    
    async def get_existing_dates_for_symbol(
        self, 
        symbol: str, 
        from_date: date, 
        to_date: date
    ) -> Set[date]:
        """
        Lấy các ngày có dữ liệu cho symbol.
        
        Args:
            symbol: Stock symbol
            from_date: Start date
            to_date: End date
            
        Returns:
            Set of existing dates
        """
        from_dt = datetime.combine(from_date, datetime.min.time())
        to_dt = datetime.combine(to_date, datetime.max.time())
        
        stmt = (
            select(StockData.date)
            .where(
                StockData.symbol == symbol,
                StockData.date >= from_dt,
                StockData.date <= to_dt
            )
        )
        result = await self.session.execute(stmt)
        dates = result.scalars().all()
        return {d.date() if isinstance(d, datetime) else d for d in dates if d}
    
    async def analyze_symbol(
        self,
        symbol: str,
        from_date: date,
        to_date: date
    ) -> Dict[str, Any]:
        """
        Phân tích missing data cho một symbol.
        
        Args:
            symbol: Stock symbol
            from_date: Start date
            to_date: End date
            
        Returns:
            Analysis result dictionary
        """
        # Get existing dates
        existing_dates = await self.get_existing_dates_for_symbol(
            symbol, from_date, to_date
        )
        
        # Calculate expected trading days
        all_trading_days = generate_trading_days(from_date, to_date)
        missing_dates = sorted(all_trading_days - existing_dates)
        
        # Categorize missing dates
        today = date.today()
        recent_missing = [d for d in missing_dates if d >= today - timedelta(days=30)]
        old_missing = [d for d in missing_dates if d < today - timedelta(days=30)]
        
        # Calculate data coverage
        coverage_pct = (len(existing_dates) / len(all_trading_days) * 100) if all_trading_days else 0.0
        
        # Severity assessment
        severity = self._assess_severity(len(recent_missing), len(old_missing), coverage_pct)
        
        # Latest data date
        latest_date = max(existing_dates) if existing_dates else None
        days_since_last_update = (today - latest_date).days if latest_date else None
        
        return {
            'symbol': symbol,
            'date_range': {
                'from': from_date.isoformat(),
                'to': to_date.isoformat()
            },
            'coverage': {
                'total_trading_days': len(all_trading_days),
                'existing_days': len(existing_dates),
                'missing_days': len(missing_dates),
                'coverage_percentage': round(coverage_pct, 2)
            },
            'missing_breakdown': {
                'recent_missing': len(recent_missing),
                'old_missing': len(old_missing)
            },
            'latest_data': {
                'date': latest_date.isoformat() if latest_date else None,
                'days_since_update': days_since_last_update
            },
            'severity': severity,
            'missing_dates_sample': [d.isoformat() for d in missing_dates[:10]]
        }
    
    def _assess_severity(
        self, 
        recent_missing: int, 
        old_missing: int, 
        coverage_pct: float
    ) -> str:
        """
        Đánh giá mức độ nghiêm trọng của missing data.
        
        Args:
            recent_missing: Number of recent missing days
            old_missing: Number of old missing days
            coverage_pct: Coverage percentage
            
        Returns:
            Severity level: CRITICAL, HIGH, MEDIUM, LOW, OK
        """
        if recent_missing > 5 or coverage_pct < 50:
            return 'CRITICAL'
        elif recent_missing > 2 or coverage_pct < 70:
            return 'HIGH'
        elif recent_missing > 0 or coverage_pct < 85:
            return 'MEDIUM'
        elif old_missing > 20 or coverage_pct < 95:
            return 'LOW'
        else:
            return 'OK'
    
    async def analyze_all(
        self,
        symbols: Optional[List[str]] = None,
        days_back: int = 90
    ) -> Dict[str, Any]:
        """
        Phân tích missing data cho tất cả hoặc một số symbols.
        
        Args:
            symbols: Optional list of symbols (None = all active)
            days_back: Number of days to analyze
            
        Returns:
            Aggregated analysis results
        """
        # Get symbols to analyze
        if symbols is None:
            symbols = await self.get_active_symbols()
        
        # Calculate date range
        to_date = date.today()
        from_date = to_date - timedelta(days=days_back)
        
        logger.info(f"🔍 Analyzing {len(symbols)} symbols from {from_date} to {to_date}")
        
        # Analyze each symbol
        symbol_results = []
        for symbol in symbols:
            try:
                result = await self.analyze_symbol(symbol, from_date, to_date)
                symbol_results.append(result)
                
                # Log if issues found
                if result['severity'] in ['CRITICAL', 'HIGH']:
                    logger.warning(
                        f"⚠️  {symbol}: {result['severity']} - "
                        f"{result['coverage']['missing_days']} missing days, "
                        f"{result['coverage']['coverage_percentage']}% coverage"
                    )
            except Exception as e:
                logger.error(f"❌ Error analyzing {symbol}: {e}")
                symbol_results.append({
                    'symbol': symbol,
                    'error': str(e),
                    'severity': 'ERROR'
                })
        
        # Aggregate statistics
        severity_counts = defaultdict(int)
        total_missing = 0
        total_coverage = 0.0
        
        for result in symbol_results:
            if 'error' not in result:
                severity_counts[result['severity']] += 1
                total_missing += result['coverage']['missing_days']
                total_coverage += result['coverage']['coverage_percentage']
        
        valid_results = [r for r in symbol_results if 'error' not in r]
        avg_coverage = total_coverage / len(valid_results) if valid_results else 0.0
        
        # Sort by severity
        severity_order = {'CRITICAL': 0, 'HIGH': 1, 'MEDIUM': 2, 'LOW': 3, 'OK': 4, 'ERROR': 5}
        symbol_results.sort(key=lambda x: severity_order.get(x.get('severity', 'ERROR'), 999))
        
        return {
            'analyzed_at': datetime.now().isoformat(),
            'date_range': {
                'from': from_date.isoformat(),
                'to': to_date.isoformat(),
                'days': days_back
            },
            'summary': {
                'total_symbols': len(symbols),
                'valid_results': len(valid_results),
                'errors': len(symbols) - len(valid_results),
                'total_missing_days': total_missing,
                'average_coverage': round(avg_coverage, 2),
                'severity_breakdown': dict(severity_counts)
            },
            'symbols': symbol_results
        }


def format_console_output(analysis: Dict[str, Any]) -> None:
    """
    Format và hiển thị kết quả ra console.
    
    Args:
        analysis: Analysis results
    """
    print("\n" + "=" * 80)
    print("📊 MISSING DATA ANALYSIS REPORT")
    print("=" * 80)
    
    summary = analysis['summary']
    date_range = analysis['date_range']
    
    print(f"\n⏰ Analyzed at: {analysis['analyzed_at']}")
    print(f"📅 Date range: {date_range['from']} to {date_range['to']} ({date_range['days']} days)")
    print(f"\n📈 Summary:")
    print(f"  Total symbols: {summary['total_symbols']}")
    print(f"  Valid results: {summary['valid_results']}")
    print(f"  Errors: {summary['errors']}")
    print(f"  Total missing days: {summary['total_missing_days']}")
    print(f"  Average coverage: {summary['average_coverage']}%")
    
    print(f"\n🚦 Severity Breakdown:")
    for severity, count in summary['severity_breakdown'].items():
        emoji = {
            'CRITICAL': '🔴',
            'HIGH': '🟠',
            'MEDIUM': '🟡',
            'LOW': '🔵',
            'OK': '🟢'
        }.get(severity, '⚪')
        print(f"  {emoji} {severity}: {count}")
    
    # Show critical and high severity symbols
    critical_symbols = [
        s for s in analysis['symbols'] 
        if s.get('severity') in ['CRITICAL', 'HIGH']
    ]
    
    if critical_symbols:
        print(f"\n⚠️  SYMBOLS REQUIRING ATTENTION ({len(critical_symbols)}):")
        print("-" * 80)
        for s in critical_symbols[:20]:  # Show top 20
            print(f"\n  {s['symbol']} [{s['severity']}]")
            print(f"    Coverage: {s['coverage']['coverage_percentage']}% "
                  f"({s['coverage']['existing_days']}/{s['coverage']['total_trading_days']} days)")
            print(f"    Missing: {s['coverage']['missing_days']} days "
                  f"(Recent: {s['missing_breakdown']['recent_missing']}, "
                  f"Old: {s['missing_breakdown']['old_missing']})")
            if s['latest_data']['days_since_update']:
                print(f"    Last update: {s['latest_data']['days_since_update']} days ago")
    
    print("\n" + "=" * 80)


def format_json_output(analysis: Dict[str, Any]) -> str:
    """
    Format kết quả dưới dạng JSON.
    
    Args:
        analysis: Analysis results
        
    Returns:
        JSON string
    """
    return json.dumps(analysis, indent=2)


async def main():
    """Main execution function."""
    parser = argparse.ArgumentParser(
        description='Check missing data in stock database',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Check last 90 days for all symbols
  python scripts/check_missing_data.py
  
  # Check last 30 days
  python scripts/check_missing_data.py --days 30
  
  # Check specific symbols
  python scripts/check_missing_data.py --symbols ACB,VCB,HPG
  
  # Output as JSON
  python scripts/check_missing_data.py --output json
        """
    )
    
    parser.add_argument(
        '--days',
        type=int,
        default=90,
        help='Number of days to check (default: 90)'
    )
    parser.add_argument(
        '--symbols',
        type=str,
        help='Comma-separated list of symbols to check (default: all active)'
    )
    parser.add_argument(
        '--output',
        choices=['console', 'json'],
        default='console',
        help='Output format (default: console)'
    )
    parser.add_argument(
        '--save',
        type=str,
        help='Save results to file'
    )
    
    args = parser.parse_args()
    
    # Parse symbols
    symbols = None
    if args.symbols:
        symbols = [s.strip().upper() for s in args.symbols.split(',')]
    
    # Run analysis
    async with async_session_maker() as session:
        analyzer = MissingDataAnalyzer(session)
        results = await analyzer.analyze_all(symbols=symbols, days_back=args.days)
    
    # Output results
    if args.output == 'console':
        format_console_output(results)
    else:
        output = format_json_output(results)
        print(output)
    
    # Save to file if requested
    if args.save:
        output_path = Path(args.save)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        with output_path.open('w') as f:
            json.dump(results, f, indent=2)
        
        logger.info(f"💾 Results saved to {output_path}")
    
    # Exit with error code if critical issues found
    critical_count = results['summary']['severity_breakdown'].get('CRITICAL', 0)
    if critical_count > 0:
        logger.error(f"❌ Found {critical_count} symbols with CRITICAL issues")
        sys.exit(1)
    
    logger.info("✅ Analysis completed successfully")
    sys.exit(0)


if __name__ == '__main__':
    asyncio.run(main())
