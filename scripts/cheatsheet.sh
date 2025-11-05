#!/bin/bash
# QUICK REFERENCE CHEAT SHEET - Missing Data Recovery
# =====================================================

cat << 'EOF'

╔══════════════════════════════════════════════════════════════════╗
║                  📋 QUICK REFERENCE GUIDE                        ║
║              Missing Data Detection & Recovery                   ║
╚══════════════════════════════════════════════════════════════════╝

┌─────────────────────────────────────────────────────────────────┐
│ 🚨 EMERGENCY RECOVERY (Database bị off vài ngày)                │
└─────────────────────────────────────────────────────────────────┘

  # Cách nhanh nhất - Interactive wizard
  ./scripts/quick_recovery.sh

┌─────────────────────────────────────────────────────────────────┐
│ 🔍 CHECK MISSING DATA                                           │
└─────────────────────────────────────────────────────────────────┘

  # Check 90 ngày gần nhất (tất cả symbols)
  python scripts/check_missing_data.py

  # Check 30 ngày
  python scripts/check_missing_data.py --days 30

  # Check specific symbols
  python scripts/check_missing_data.py --symbols ACB,VCB,HPG

  # Export JSON
  python scripts/check_missing_data.py --output json --save report.json

┌─────────────────────────────────────────────────────────────────┐
│ 🏥 HEALTH CHECK APIs                                            │
└─────────────────────────────────────────────────────────────────┘

  # Basic check (no DB)
  curl http://localhost:8000/health

  # DB connection check
  curl http://localhost:8000/health/database

  # Full detailed report
  curl http://localhost:8000/health/detailed

  # Database stats
  curl http://localhost:8000/admin/stats

┌─────────────────────────────────────────────────────────────────┐
│ 🔄 SYNC MISSING DATA                                            │
└─────────────────────────────────────────────────────────────────┘

  # Dùng script helper (recommended)
  ./scripts/sync_missing_data.sh                    # 1 year, parallel
  ./scripts/sync_missing_data.sh 2                  # 2 years
  ./scripts/sync_missing_data.sh 1 sequential       # Safe mode

  # API trực tiếp
  curl -X POST http://localhost:8000/admin/sync-all-missing \
    -H "Content-Type: application/json" \
    -d '{"years_back": 1, "parallel": true, "max_workers": 2}'

┌─────────────────────────────────────────────────────────────────┐
│ 🧪 TESTING                                                      │
└─────────────────────────────────────────────────────────────────┘

  # Test all health APIs
  ./scripts/test_health_apis.sh

  # Test missing data script
  python scripts/check_missing_data.py --help

┌─────────────────────────────────────────────────────────────────┐
│ 🐘 DATABASE QUERIES (PostgreSQL)                                │
└─────────────────────────────────────────────────────────────────┘

  # Connect to database
  psql "postgres://app:PASS@api-trade-huongtr1112.b.aivencloud.com:22198/app?sslmode=require"

  # Check table sizes
  SELECT schemaname, tablename, 
         pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) AS size
  FROM pg_tables WHERE schemaname = 'vni'
  ORDER BY pg_total_relation_size(schemaname||'.'||tablename) DESC;

  # Count records per symbol
  SELECT symbol, COUNT(*) as days
  FROM vni.stock_data
  GROUP BY symbol
  ORDER BY days DESC
  LIMIT 20;

  # Find missing dates for a symbol
  SELECT d::date
  FROM generate_series('2025-10-01'::date, '2025-11-04'::date, '1 day'::interval) d
  WHERE d::date NOT IN (
    SELECT date::date FROM vni.stock_data WHERE symbol = 'ACB'
  )
  AND EXTRACT(DOW FROM d) NOT IN (0, 6);  -- Exclude weekends

┌─────────────────────────────────────────────────────────────────┐
│ 🔧 TROUBLESHOOTING                                              │
└─────────────────────────────────────────────────────────────────┘

  Problem: Database connection failed
  Solution:
    - Check .env file: cat .env | grep DATABASE_URL
    - Test connection: psql "$DATABASE_URL"
    - Verify database is running

  Problem: Database nearly full (>90%)
  Solution:
    - Delete old data: DELETE FROM vni.stock_data WHERE date < NOW() - INTERVAL '3 years';
    - Vacuum: VACUUM FULL vni.stock_data;
    - Check sizes: See database queries section above

  Problem: Data is stale (not updated)
  Solution:
    - Run sync: ./scripts/sync_missing_data.sh
    - Check cron jobs: crontab -l
    - Verify API is running: curl http://localhost:8000/health

  Problem: Script fails with import error
  Solution:
    - Install deps: pip install -r requirements.txt
    - Check Python version: python --version (need 3.10+)
    - Activate venv if needed

┌─────────────────────────────────────────────────────────────────┐
│ ⏰ AUTOMATION (Cron Jobs)                                       │
└─────────────────────────────────────────────────────────────────┘

  # Edit crontab
  crontab -e

  # Daily health check (9 AM)
  0 9 * * * curl http://localhost:8000/health/detailed > /var/log/health.log

  # Daily sync (4 PM, after market close)
  0 16 * * 1-5 /path/to/stock-api/scripts/sync_missing_data.sh 1 sequential

  # Weekly report (Monday 8 AM)
  0 8 * * 1 python /path/to/stock-api/scripts/check_missing_data.py --save /var/log/weekly.json

┌─────────────────────────────────────────────────────────────────┐
│ 📊 SEVERITY LEVELS                                              │
└─────────────────────────────────────────────────────────────────┘

  🔴 CRITICAL - Immediate action required
     - Recent missing > 5 days
     - Coverage < 50%
     - DB connection failed
     - DB size > 95%

  🟡 WARNING - Should be addressed soon
     - Recent missing > 2 days
     - Coverage < 80%
     - DB size > 85%

  🟢 HEALTHY - All good
     - Coverage > 95%
     - Data fresh (< 2 days)

┌─────────────────────────────────────────────────────────────────┐
│ 📚 DOCUMENTATION FILES                                          │
└─────────────────────────────────────────────────────────────────┘

  MISSING_DATA_RECOVERY.md              - Main recovery guide
  DB_HEALTH_GUIDE.md                    - Health monitoring details
  MISSING_DATA_IMPLEMENTATION_SUMMARY.md - Technical summary
  API_DOCS.md                           - API reference

┌─────────────────────────────────────────────────────────────────┐
│ 🚀 QUICK START WORKFLOW                                        │
└─────────────────────────────────────────────────────────────────┘

  1. Check health
     curl http://localhost:8000/health/detailed

  2. Analyze missing data
     python scripts/check_missing_data.py --days 30

  3. Sync if needed
     ./scripts/sync_missing_data.sh 1 sequential

  4. Verify
     curl http://localhost:8000/health/detailed

  5. Setup automation
     crontab -e  # Add daily sync job

┌─────────────────────────────────────────────────────────────────┐
│ 💡 TIPS & BEST PRACTICES                                       │
└─────────────────────────────────────────────────────────────────┘

  ✅ Free tier (1GB RAM, 1 CPU):
     - Use sequential mode for safety
     - Max 2-3 workers
     - Keep data < 5 years
     - Monitor size regularly

  ✅ Daily routine:
     - Check health every morning
     - Sync after market close (4 PM)
     - Review weekly reports

  ✅ Before sync:
     - Check disk space
     - Verify API is running
     - Review health status

  ✅ After sync:
     - Verify success rate
     - Check for errors
     - Monitor database size

╔══════════════════════════════════════════════════════════════════╗
║  Need help? Check documentation in /docs folder                  ║
║  Version: 2.1.0 | Last updated: 2025-11-04                       ║
╚══════════════════════════════════════════════════════════════════╝

EOF
