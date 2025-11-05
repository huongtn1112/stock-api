# 🏥 Database Health Monitoring & Missing Data Recovery

> **Tuân thủ nguyên tắc vàng**: Đơn nhiệm, Config-driven, Stateless, Reproducible, Clean code

Hướng dẫn sử dụng các công cụ monitor và recovery database khi bị thiếu dữ liệu.

---

## 📋 Mục lục

1. [Health Check API](#health-check-api)
2. [Missing Data Detection](#missing-data-detection)
3. [Data Recovery](#data-recovery)
4. [Troubleshooting](#troubleshooting)

---

## 🏥 Health Check API

### 1. Basic Health Check

**Endpoint:** `GET /health`

Kiểm tra cơ bản xem API có hoạt động không (không cần database).

```bash
curl http://localhost:8000/health
```

**Response:**
```json
{
  "status": "ok",
  "service": "stock-api",
  "version": "2.1"
}
```

### 2. Database Health Check

**Endpoint:** `GET /health/database`

Kiểm tra kết nối database (quick check).

```bash
curl http://localhost:8000/health/database
```

**Response:**
```json
{
  "status": "healthy",
  "message": "Database connection is healthy",
  "checked_at": "2025-11-04T10:30:00",
  "details": {
    "connected": true
  }
}
```

### 3. Detailed Health Check

**Endpoint:** `GET /health/detailed`

Kiểm tra toàn diện sức khỏe database.

```bash
curl http://localhost:8000/health/detailed
```

**Response:**
```json
{
  "overall_status": "warning",
  "checked_at": "2025-11-04T10:30:00",
  "summary": {
    "total_checks": 5,
    "healthy": 3,
    "warnings": 2,
    "critical": 0,
    "unknown": 0
  },
  "checks": [
    {
      "name": "database_connection",
      "status": "healthy",
      "message": "Database connection is healthy",
      "details": {"connected": true}
    },
    {
      "name": "database_size",
      "status": "warning",
      "message": "Database usage high: 87.5% used",
      "details": {
        "size_mb": 896.5,
        "size_gb": 0.875,
        "limit_gb": 1.0,
        "usage_percentage": 87.5
      }
    },
    {
      "name": "data_freshness",
      "status": "healthy",
      "message": "Data is fresh: 1 days old",
      "details": {
        "latest_date": "2025-11-03",
        "days_old": 1
      }
    },
    {
      "name": "missing_data",
      "status": "warning",
      "message": "Missing data detected: 15.2% missing",
      "details": {
        "date_range": {"from": "2025-10-04", "to": "2025-11-04"},
        "coverage_percentage": 84.8,
        "missing_percentage": 15.2,
        "missing_records": 152
      }
    },
    {
      "name": "table_statistics",
      "status": "healthy",
      "message": "Table statistics healthy",
      "details": {
        "stock_config_total": 100,
        "stock_config_active": 50,
        "stock_data_total": 125000,
        "avg_days_per_symbol": 2500
      }
    }
  ],
  "recommendations": [
    {
      "severity": "warning",
      "message": "Some missing data detected. Consider syncing.",
      "action": "Run sync for affected symbols"
    }
  ]
}
```

### Health Status Levels

- **healthy** 🟢: Mọi thứ hoạt động tốt
- **warning** 🟡: Có vấn đề nhỏ cần chú ý
- **critical** 🔴: Vấn đề nghiêm trọng cần xử lý ngay
- **unknown** ⚪: Không thể kiểm tra

---

## 🔍 Missing Data Detection

### Script: `check_missing_data.py`

Script Python để phân tích chi tiết missing data trong database.

#### Cài đặt

```bash
# Đảm bảo đã cài dependencies
pip install -r requirements.txt
```

#### Sử dụng cơ bản

```bash
# Check 90 ngày gần nhất cho tất cả symbols
python scripts/check_missing_data.py

# Check 30 ngày gần nhất
python scripts/check_missing_data.py --days 30

# Check specific symbols
python scripts/check_missing_data.py --symbols ACB,VCB,HPG

# Output dưới dạng JSON
python scripts/check_missing_data.py --output json

# Lưu kết quả ra file
python scripts/check_missing_data.py --save /tmp/missing_data_report.json
```

#### Output mẫu

```
================================================================================
📊 MISSING DATA ANALYSIS REPORT
================================================================================

⏰ Analyzed at: 2025-11-04T10:30:00
📅 Date range: 2025-08-05 to 2025-11-04 (90 days)

📈 Summary:
  Total symbols: 50
  Valid results: 50
  Errors: 0
  Total missing days: 342
  Average coverage: 87.5%

🚦 Severity Breakdown:
  🔴 CRITICAL: 3
  🟠 HIGH: 5
  🟡 MEDIUM: 12
  🔵 LOW: 20
  🟢 OK: 10

⚠️  SYMBOLS REQUIRING ATTENTION (8):

  ACB [CRITICAL]
    Coverage: 45.2% (29/64 days)
    Missing: 35 days (Recent: 8, Old: 27)
    Last update: 5 days ago

  VCB [HIGH]
    Coverage: 68.8% (44/64 days)
    Missing: 20 days (Recent: 3, Old: 17)
    Last update: 2 days ago
```

#### Severity Assessment

Script tự động đánh giá mức độ nghiêm trọng:

- **CRITICAL** 🔴: 
  - Recent missing > 5 days
  - Coverage < 50%
  
- **HIGH** 🟠:
  - Recent missing > 2 days
  - Coverage < 70%
  
- **MEDIUM** 🟡:
  - Recent missing > 0 days
  - Coverage < 85%
  
- **LOW** 🔵:
  - Old missing > 20 days
  - Coverage < 95%
  
- **OK** 🟢:
  - Coverage ≥ 95%
  - Minimal missing data

---

## 🔄 Data Recovery

### Method 1: Script Helper (Khuyên dùng)

Script bash để sync missing data một cách dễ dàng.

```bash
# Sync 1 năm gần nhất (mặc định, parallel mode)
./scripts/sync_missing_data.sh

# Sync 2 năm gần nhất
./scripts/sync_missing_data.sh 2

# Sync 1 năm, sequential mode (an toàn hơn cho free tier)
./scripts/sync_missing_data.sh 1 sequential

# Sync với custom max_workers
./scripts/sync_missing_data.sh 1 parallel 3
```

**Output:**
```
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
🔄 Stock Data Sync - Missing Data Recovery
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Configuration:
  API URL: http://localhost:8000
  Years back: 1
  Mode: parallel (true)
  Max workers: 2

[1/3] Checking API health...
✅ API is healthy

[2/3] Checking database health...
  Database status: warning
⚠️  Database has warnings

[3/3] Syncing missing data...
This may take several minutes...

✅ Sync completed successfully

📊 Summary:
  total_symbols: 50
  success: 48
  errors: 2
  total_records_inserted: 1234
  success_rate: 96%

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
✅ Mission accomplished!
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

### Method 2: Direct API Call

**Endpoint:** `POST /admin/sync-all-missing`

```bash
# Sync 1 năm, parallel mode, 2 workers
curl -X POST http://localhost:8000/admin/sync-all-missing \
  -H "Content-Type: application/json" \
  -d '{
    "years_back": 1,
    "parallel": true,
    "max_workers": 2
  }'
```

**Request Parameters:**

- `years_back` (optional): Số năm cần sync (default: từ settings)
- `parallel` (optional): Chạy parallel hay sequential (default: true)
- `max_workers` (optional): Số workers đồng thời (default: 2, max 3 cho free tier)

**Response:**
```json
{
  "status": "completed",
  "summary": {
    "total_symbols": 50,
    "success": 48,
    "errors": 2,
    "no_data": 0,
    "up_to_date": 15,
    "total_records_inserted": 1234,
    "success_rate": "96.0%",
    "error_rate": "4.0%",
    "avg_records_per_symbol": 24.68,
    "date_range": {
      "from": "2024-11-04",
      "to": "2025-11-04",
      "years": 1
    },
    "optimization": {
      "parallel": true,
      "max_workers": 2,
      "note": "Free tier optimized: 3 max workers, isolated sessions"
    }
  },
  "details": [...]
}
```

---

## 🚨 Troubleshooting

### Vấn đề 1: Database connection failed

**Triệu chứng:**
```json
{
  "name": "database_connection",
  "status": "critical",
  "message": "Database connection failed: ..."
}
```

**Giải pháp:**
1. Kiểm tra DATABASE_URL trong `.env`
2. Verify database server đang chạy
3. Check network connectivity
4. Verify credentials

```bash
# Test connection manually
psql "postgres://app:PASS@api-trade-huongtr1112.b.aivencloud.com:22198/app?sslmode=require"
```

### Vấn đề 2: Database nearly full

**Triệu chứng:**
```json
{
  "name": "database_size",
  "status": "critical",
  "message": "Database nearly full: 97.5% used",
  "details": {"size_gb": 0.975, "limit_gb": 1.0}
}
```

**Giải pháp:**
1. Archive old data
2. Delete unnecessary records
3. Optimize storage
4. Consider upgrading plan

```sql
-- Check table sizes
SELECT 
  schemaname,
  tablename,
  pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) AS size
FROM pg_tables
WHERE schemaname = 'vni'
ORDER BY pg_total_relation_size(schemaname||'.'||tablename) DESC;

-- Delete old data (example: > 5 years)
DELETE FROM vni.stock_data 
WHERE date < NOW() - INTERVAL '5 years';
```

### Vấn đề 3: Data is stale

**Triệu chứng:**
```json
{
  "name": "data_freshness",
  "status": "critical",
  "message": "Data is stale: 7 days old"
}
```

**Giải pháp:**
```bash
# Run sync immediately
./scripts/sync_missing_data.sh 1

# Or specific date range
curl -X POST http://localhost:8000/admin/backfill \
  -H "Content-Type: application/json" \
  -d '{
    "from_date": "2025-10-25",
    "to_date": "2025-11-04",
    "parallel": true
  }'
```

### Vấn đề 4: High missing data

**Triệu chứng:**
```json
{
  "name": "missing_data",
  "status": "critical",
  "message": "Critical missing data: 35.2% missing"
}
```

**Giải pháp:**

1. **Identify affected symbols:**
```bash
python scripts/check_missing_data.py --days 30 --output json > /tmp/report.json
```

2. **Sync all missing data:**
```bash
./scripts/sync_missing_data.sh 1 sequential
```

3. **Verify after sync:**
```bash
curl http://localhost:8000/health/detailed
```

---

## 📊 Monitoring Best Practices

### 1. Định kỳ check health

```bash
# Tạo cron job để check daily
0 9 * * * curl http://localhost:8000/health/detailed > /var/log/stock-api-health.log
```

### 2. Tự động sync missing data

```bash
# Cron job để sync daily (4PM after market close)
0 16 * * 1-5 /home/user/stock-api/scripts/sync_missing_data.sh 1 sequential
```

### 3. Alert on critical issues

Sử dụng monitoring tools (Prometheus, Grafana, Telegram bot) để alert khi:
- Database connection fails
- Database > 90% full
- Data stale > 3 days
- Missing data > 20%

### 4. Log rotation

```bash
# Cleanup old sync logs
find /tmp/sync_response_*.json -mtime +7 -delete
```

---

## 📝 Notes cho Free Tier (1GB RAM, 1 CPU)

⚠️ **Important:** Database chỉ có 1GB RAM và 1 CPU, cần tối ưu:

1. **Sync mode:**
   - Ưu tiên `sequential` thay vì `parallel` để tránh overload
   - Max workers: 2-3 (không nên > 3)

2. **Data retention:**
   - Giữ tối đa 3-5 năm data
   - Archive/delete data cũ thường xuyên

3. **Monitoring:**
   - Check database size thường xuyên
   - Alert khi > 85% capacity

4. **Optimization:**
   - Vacuum database định kỳ
   - Index optimization
   - Query optimization

---

## 🔗 Related Documentation

- [API Documentation](API_DOCS.md)
- [Sync Service Guide](DAILY_BATCH_API.md)
- [Architecture Overview](ARCHITECTURE_V2.md)

---

**Last Updated:** 2025-11-04  
**Maintained by:** Stock API Team
