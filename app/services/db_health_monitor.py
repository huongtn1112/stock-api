"""
🏥 Database Health Monitoring Service
======================================

Tuân thủ nguyên tắc vàng:
1. Đơn nhiệm: Monitor database health
2. Tách logic/IO: Service pattern
3. Config-driven: Thresholds configurable
4. Stateless: Mỗi check độc lập
5. Reproducible: Consistent results
6. Logging chuẩn: Structured logging
7. Clean code: Type hints, docstrings

Purpose:
    Service để monitor và detect database health issues.
    Cảnh báo sớm về các vấn đề tiềm ẩn.
"""

import logging
from datetime import datetime, date, timedelta
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, asdict
from enum import Enum

from sqlalchemy import text, select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import StockConfig, StockData
from app.services.trading_calendar import generate_trading_days

logger = logging.getLogger(__name__)


class HealthStatus(str, Enum):
    """Health status levels."""
    HEALTHY = "healthy"
    WARNING = "warning"
    CRITICAL = "critical"
    UNKNOWN = "unknown"


@dataclass
class HealthCheck:
    """
    Health check result.
    
    Attributes:
        name: Check name
        status: Health status
        message: Human-readable message
        details: Additional details
        checked_at: Check timestamp
    """
    name: str
    status: HealthStatus
    message: str
    details: Dict[str, Any]
    checked_at: datetime = None
    
    def __post_init__(self):
        if self.checked_at is None:
            self.checked_at = datetime.now()
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        result = asdict(self)
        result['status'] = self.status.value
        result['checked_at'] = self.checked_at.isoformat()
        return result


class DatabaseHealthMonitor:
    """
    Database health monitoring service.
    
    Tuân thủ nguyên tắc:
    - Single Responsibility: Chỉ monitor DB health
    - Dependency Injection: Session injected
    - Type-safe: Full type hints
    """
    
    # Thresholds (configurable)
    CRITICAL_MISSING_DATA_DAYS = 7
    WARNING_MISSING_DATA_DAYS = 3
    CRITICAL_STALE_DATA_DAYS = 5
    WARNING_STALE_DATA_DAYS = 2
    WARNING_LOW_COVERAGE_PCT = 80.0
    CRITICAL_LOW_COVERAGE_PCT = 50.0
    
    def __init__(self, session: AsyncSession):
        """
        Initialize monitor.
        
        Args:
            session: Database session
        """
        self.session = session
    
    async def check_database_connection(self) -> HealthCheck:
        """
        Kiểm tra kết nối database.
        
        Returns:
            HealthCheck result
        """
        try:
            # Simple query to test connection
            result = await self.session.execute(text("SELECT 1"))
            _ = result.scalar()
            
            return HealthCheck(
                name="database_connection",
                status=HealthStatus.HEALTHY,
                message="Database connection is healthy",
                details={"connected": True}
            )
        except Exception as e:
            logger.error(f"Database connection failed: {e}")
            return HealthCheck(
                name="database_connection",
                status=HealthStatus.CRITICAL,
                message=f"Database connection failed: {str(e)}",
                details={"connected": False, "error": str(e)}
            )
    
    async def check_database_size(self) -> HealthCheck:
        """
        Kiểm tra dung lượng database.
        
        Note: Free tier Aiven PostgreSQL có limit 1GB
        
        Returns:
            HealthCheck result
        """
        try:
            # Query database size
            query = text("""
                SELECT pg_database_size(current_database()) as size_bytes
            """)
            result = await self.session.execute(query)
            size_bytes = result.scalar()
            
            size_mb = size_bytes / (1024 * 1024)
            size_gb = size_bytes / (1024 * 1024 * 1024)
            
            # Free tier limit is 1GB
            limit_gb = 1.0
            usage_pct = (size_gb / limit_gb) * 100
            
            # Determine status
            if usage_pct >= 95:
                status = HealthStatus.CRITICAL
                message = f"Database nearly full: {usage_pct:.1f}% used"
            elif usage_pct >= 85:
                status = HealthStatus.WARNING
                message = f"Database usage high: {usage_pct:.1f}% used"
            else:
                status = HealthStatus.HEALTHY
                message = f"Database size healthy: {usage_pct:.1f}% used"
            
            return HealthCheck(
                name="database_size",
                status=status,
                message=message,
                details={
                    "size_bytes": size_bytes,
                    "size_mb": round(size_mb, 2),
                    "size_gb": round(size_gb, 4),
                    "limit_gb": limit_gb,
                    "usage_percentage": round(usage_pct, 2)
                }
            )
        except Exception as e:
            logger.error(f"Failed to check database size: {e}")
            return HealthCheck(
                name="database_size",
                status=HealthStatus.UNKNOWN,
                message=f"Failed to check database size: {str(e)}",
                details={"error": str(e)}
            )
    
    async def check_data_freshness(self) -> HealthCheck:
        """
        Kiểm tra độ mới của dữ liệu.
        
        Cảnh báo nếu dữ liệu quá cũ (không được cập nhật).
        
        Returns:
            HealthCheck result
        """
        try:
            # Get latest data date across all symbols
            stmt = select(func.max(StockData.date))
            result = await self.session.execute(stmt)
            latest_date_dt = result.scalar()
            
            if latest_date_dt is None:
                return HealthCheck(
                    name="data_freshness",
                    status=HealthStatus.CRITICAL,
                    message="No data found in database",
                    details={"latest_date": None, "days_old": None}
                )
            
            latest_date = latest_date_dt.date() if isinstance(latest_date_dt, datetime) else latest_date_dt
            today = date.today()
            days_old = (today - latest_date).days
            
            # Determine status based on age
            if days_old >= self.CRITICAL_STALE_DATA_DAYS:
                status = HealthStatus.CRITICAL
                message = f"Data is stale: {days_old} days old"
            elif days_old >= self.WARNING_STALE_DATA_DAYS:
                status = HealthStatus.WARNING
                message = f"Data may be stale: {days_old} days old"
            else:
                status = HealthStatus.HEALTHY
                message = f"Data is fresh: {days_old} days old"
            
            return HealthCheck(
                name="data_freshness",
                status=status,
                message=message,
                details={
                    "latest_date": latest_date.isoformat(),
                    "days_old": days_old,
                    "warning_threshold": self.WARNING_STALE_DATA_DAYS,
                    "critical_threshold": self.CRITICAL_STALE_DATA_DAYS
                }
            )
        except Exception as e:
            logger.error(f"Failed to check data freshness: {e}")
            return HealthCheck(
                name="data_freshness",
                status=HealthStatus.UNKNOWN,
                message=f"Failed to check data freshness: {str(e)}",
                details={"error": str(e)}
            )
    
    async def check_missing_data(self, days_back: int = 30) -> HealthCheck:
        """
        Kiểm tra missing data gần đây.
        
        Args:
            days_back: Number of days to check
            
        Returns:
            HealthCheck result
        """
        try:
            # Get active symbols
            stmt = select(StockConfig.symbol).where(StockConfig.is_active == True)
            result = await self.session.execute(stmt)
            symbols = list(result.scalars().all())
            
            if not symbols:
                return HealthCheck(
                    name="missing_data",
                    status=HealthStatus.WARNING,
                    message="No active symbols configured",
                    details={"active_symbols": 0}
                )
            
            # Calculate date range
            to_date = date.today()
            from_date = to_date - timedelta(days=days_back)
            
            # Get expected trading days
            all_trading_days = generate_trading_days(from_date, to_date)
            expected_records = len(all_trading_days) * len(symbols)
            
            # Count actual records
            from_dt = datetime.combine(from_date, datetime.min.time())
            to_dt = datetime.combine(to_date, datetime.max.time())
            
            count_stmt = (
                select(func.count())
                .select_from(StockData)
                .where(
                    StockData.symbol.in_(symbols),
                    StockData.date >= from_dt,
                    StockData.date <= to_dt
                )
            )
            result = await self.session.execute(count_stmt)
            actual_records = result.scalar() or 0
            
            # Calculate missing
            missing_records = expected_records - actual_records
            coverage_pct = (actual_records / expected_records * 100) if expected_records > 0 else 0.0
            missing_pct = 100 - coverage_pct
            
            # Determine status
            if coverage_pct < self.CRITICAL_LOW_COVERAGE_PCT:
                status = HealthStatus.CRITICAL
                message = f"Critical missing data: {missing_pct:.1f}% missing"
            elif coverage_pct < self.WARNING_LOW_COVERAGE_PCT:
                status = HealthStatus.WARNING
                message = f"Missing data detected: {missing_pct:.1f}% missing"
            else:
                status = HealthStatus.HEALTHY
                message = f"Data coverage good: {coverage_pct:.1f}%"
            
            return HealthCheck(
                name="missing_data",
                status=status,
                message=message,
                details={
                    "date_range": {
                        "from": from_date.isoformat(),
                        "to": to_date.isoformat(),
                        "days": days_back
                    },
                    "active_symbols": len(symbols),
                    "expected_trading_days": len(all_trading_days),
                    "expected_records": expected_records,
                    "actual_records": actual_records,
                    "missing_records": missing_records,
                    "coverage_percentage": round(coverage_pct, 2),
                    "missing_percentage": round(missing_pct, 2)
                }
            )
        except Exception as e:
            logger.error(f"Failed to check missing data: {e}")
            return HealthCheck(
                name="missing_data",
                status=HealthStatus.UNKNOWN,
                message=f"Failed to check missing data: {str(e)}",
                details={"error": str(e)}
            )
    
    async def check_table_statistics(self) -> HealthCheck:
        """
        Kiểm tra thống kê các bảng chính.
        
        Returns:
            HealthCheck result
        """
        try:
            # Count records in main tables
            stats = {}
            
            # StockConfig count
            config_stmt = select(func.count()).select_from(StockConfig)
            result = await self.session.execute(config_stmt)
            stats['stock_config_total'] = result.scalar() or 0
            
            # Active symbols count
            active_stmt = select(func.count()).select_from(StockConfig).where(
                StockConfig.is_active == True
            )
            result = await self.session.execute(active_stmt)
            stats['stock_config_active'] = result.scalar() or 0
            
            # StockData count
            data_stmt = select(func.count()).select_from(StockData)
            result = await self.session.execute(data_stmt)
            stats['stock_data_total'] = result.scalar() or 0
            
            # Check if we have reasonable data
            if stats['stock_config_active'] == 0:
                status = HealthStatus.WARNING
                message = "No active symbols configured"
            elif stats['stock_data_total'] == 0:
                status = HealthStatus.CRITICAL
                message = "No stock data in database"
            elif stats['stock_data_total'] < stats['stock_config_active'] * 100:
                status = HealthStatus.WARNING
                message = "Low data volume (avg < 100 days per symbol)"
            else:
                status = HealthStatus.HEALTHY
                message = "Table statistics healthy"
            
            avg_days_per_symbol = (
                stats['stock_data_total'] / stats['stock_config_active']
                if stats['stock_config_active'] > 0 else 0
            )
            
            return HealthCheck(
                name="table_statistics",
                status=status,
                message=message,
                details={
                    **stats,
                    "avg_days_per_symbol": round(avg_days_per_symbol, 2)
                }
            )
        except Exception as e:
            logger.error(f"Failed to check table statistics: {e}")
            return HealthCheck(
                name="table_statistics",
                status=HealthStatus.UNKNOWN,
                message=f"Failed to check table statistics: {str(e)}",
                details={"error": str(e)}
            )
    
    async def run_all_checks(self) -> Dict[str, Any]:
        """
        Chạy tất cả health checks.
        
        Returns:
            Aggregated health check results
        """
        logger.info("🏥 Running all health checks...")
        
        # Run all checks
        checks = [
            await self.check_database_connection(),
            await self.check_database_size(),
            await self.check_data_freshness(),
            await self.check_missing_data(days_back=30),
            await self.check_table_statistics()
        ]
        
        # Determine overall status
        statuses = [check.status for check in checks]
        
        if HealthStatus.CRITICAL in statuses:
            overall_status = HealthStatus.CRITICAL
        elif HealthStatus.UNKNOWN in statuses:
            overall_status = HealthStatus.UNKNOWN
        elif HealthStatus.WARNING in statuses:
            overall_status = HealthStatus.WARNING
        else:
            overall_status = HealthStatus.HEALTHY
        
        # Count by status
        status_counts = {
            HealthStatus.HEALTHY: sum(1 for s in statuses if s == HealthStatus.HEALTHY),
            HealthStatus.WARNING: sum(1 for s in statuses if s == HealthStatus.WARNING),
            HealthStatus.CRITICAL: sum(1 for s in statuses if s == HealthStatus.CRITICAL),
            HealthStatus.UNKNOWN: sum(1 for s in statuses if s == HealthStatus.UNKNOWN)
        }
        
        return {
            "overall_status": overall_status.value,
            "checked_at": datetime.now().isoformat(),
            "summary": {
                "total_checks": len(checks),
                "healthy": status_counts[HealthStatus.HEALTHY],
                "warnings": status_counts[HealthStatus.WARNING],
                "critical": status_counts[HealthStatus.CRITICAL],
                "unknown": status_counts[HealthStatus.UNKNOWN]
            },
            "checks": [check.to_dict() for check in checks]
        }
