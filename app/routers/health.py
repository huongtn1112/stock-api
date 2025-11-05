"""
🏥 Health Check Router
======================

Tuân thủ nguyên tắc vàng:
1. Đơn nhiệm: Health checks only
2. Tách logic/IO: Delegate to service
3. RESTful API design
4. Comprehensive monitoring

Endpoints:
- GET /health - Basic health check
- GET /health/database - Database health check
- GET /health/detailed - Full health report
"""
from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.services.db_health_monitor import DatabaseHealthMonitor

router = APIRouter()


@router.get("/health")
def health_check():
    """
    ✅ Basic health check endpoint.
    
    Lightweight check without database connection.
    Use for load balancer / uptime monitoring.
    
    Returns:
        Simple status response
    """
    return {
        "status": "ok",
        "service": "stock-api",
        "version": "2.1"
    }


@router.get("/health/database")
async def database_health_check(
    db: AsyncSession = Depends(get_db),
    detailed: bool = Query(False, description="Include detailed checks")
):
    """
    🏥 Database health check endpoint.
    
    Kiểm tra:
    - Database connection
    - Database size (free tier: 1GB limit)
    - Data freshness
    - Missing data (last 30 days)
    - Table statistics
    
    Args:
        db: Database session
        detailed: If True, run all checks. If False, only connection check.
        
    Returns:
        Database health status and details
    """
    monitor = DatabaseHealthMonitor(db)
    
    if detailed:
        # Run all health checks
        result = await monitor.run_all_checks()
        return result
    else:
        # Quick connection check only
        check = await monitor.check_database_connection()
        return {
            "status": check.status.value,
            "message": check.message,
            "checked_at": check.checked_at.isoformat(),
            "details": check.details
        }


@router.get("/health/detailed")
async def detailed_health_check(
    db: AsyncSession = Depends(get_db),
    days_back: int = Query(30, ge=1, le=365, description="Days to check for missing data")
):
    """
    📊 Comprehensive health check.
    
    Chạy tất cả health checks và trả về báo cáo chi tiết.
    
    Checks performed:
    1. Database connection
    2. Database size (1GB limit for free tier)
    3. Data freshness (last update)
    4. Missing data detection
    5. Table statistics
    
    Args:
        db: Database session
        days_back: Number of days to check for missing data
        
    Returns:
        Comprehensive health report with:
        - Overall status (healthy/warning/critical)
        - Individual check results
        - Recommendations
    """
    monitor = DatabaseHealthMonitor(db)
    
    # Run all checks
    result = await monitor.run_all_checks()
    
    # Add recommendations based on status
    recommendations = []
    
    for check in result['checks']:
        if check['status'] == 'critical':
            if check['name'] == 'database_connection':
                recommendations.append({
                    "severity": "critical",
                    "message": "Database connection failed. Check database availability and credentials.",
                    "action": "Verify DATABASE_URL and database server status"
                })
            elif check['name'] == 'database_size':
                recommendations.append({
                    "severity": "critical",
                    "message": "Database nearly full. Clean up old data or upgrade plan.",
                    "action": "Consider archiving old data or increasing storage limit"
                })
            elif check['name'] == 'data_freshness':
                recommendations.append({
                    "severity": "critical",
                    "message": "Data is stale. Run sync to update.",
                    "action": "curl -X POST http://localhost:8000/admin/sync-all-missing"
                })
            elif check['name'] == 'missing_data':
                recommendations.append({
                    "severity": "critical",
                    "message": "Significant missing data detected.",
                    "action": "curl -X POST http://localhost:8000/admin/sync-all-missing -H 'Content-Type: application/json' -d '{\"years_back\": 1, \"parallel\": true}'"
                })
        elif check['status'] == 'warning':
            if check['name'] == 'database_size':
                recommendations.append({
                    "severity": "warning",
                    "message": "Database usage is high. Monitor closely.",
                    "action": "Review data retention policy"
                })
            elif check['name'] == 'missing_data':
                recommendations.append({
                    "severity": "warning",
                    "message": "Some missing data detected. Consider syncing.",
                    "action": "Run sync for affected symbols"
                })
    
    result['recommendations'] = recommendations
    
    return result


@router.get("/test")
def test_endpoint():
    """Test endpoint without database."""
    return {"message": "Test endpoint working", "timestamp": "2025-10-11"}
