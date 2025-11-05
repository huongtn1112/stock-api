# 🚨 HƯỚNG DẪN XỬ LÝ DATABASE BỊ THIẾU DỮ LIỆU

> **Tình huống:** Database của bạn bị off vài ngày, dẫn đến thiếu dữ liệu.  
> **Giải pháp:** Sử dụng các công cụ được cung cấp để detect và recover.

---

## 📋 Quick Start

### Bước 1: Kiểm tra tình trạng database

```bash
# Chạy script check missing data
python scripts/check_missing_data.py --days 90

# Hoặc dùng API
curl http://localhost:8000/health/detailed
```

### Bước 2: Sync missing data

```bash
# Cách dễ nhất: Dùng script helper
./scripts/sync_missing_data.sh

# Hoặc dùng API trực tiếp
curl -X POST http://localhost:8000/admin/sync-all-missing \
  -H "Content-Type: application/json" \
  -d '{"years_back": 1, "parallel": true, "max_workers": 2}'
```

### Bước 3: Verify kết quả

```bash
# Check lại sau khi sync
python scripts/check_missing_data.py --days 30

# Hoặc
curl http://localhost:8000/health/detailed
```

---

## 🛠️ Công cụ có sẵn

### 1. Script: `check_missing_data.py`

**Mục đích:** Phân tích chi tiết missing data trong database

**Sử dụng:**
```bash
# Check 90 ngày gần nhất (mặc định)
python scripts/check_missing_data.py

# Check 30 ngày
python scripts/check_missing_data.py --days 30

# Check specific symbols
python scripts/check_missing_data.py --symbols ACB,VCB,HPG

# Export JSON để phân tích thêm
python scripts/check_missing_data.py --output json --save /tmp/report.json
```

**Output:**
- Tổng hợp statistics
- Severity breakdown (CRITICAL, HIGH, MEDIUM, LOW, OK)
- Chi tiết từng symbol bị thiếu data
- Recommendations

### 2. Script: `sync_missing_data.sh`

**Mục đích:** Sync missing data một cách dễ dàng

**Sử dụng:**
```bash
# Sync 1 năm gần nhất (mặc định, parallel)
./scripts/sync_missing_data.sh

# Sync 2 năm
./scripts/sync_missing_data.sh 2

# Sequential mode (an toàn hơn cho free tier)
./scripts/sync_missing_data.sh 1 sequential

# Custom max workers
./scripts/sync_missing_data.sh 1 parallel 3
```

**Features:**
- ✅ Auto check API health trước khi sync
- ✅ Check database health
- ✅ Progress indicators
- ✅ Formatted summary
- 💾 Save response to `/tmp/sync_response_*.json`

### 3. API Endpoints

#### GET /health/detailed
Kiểm tra toàn diện sức khỏe database

```bash
curl http://localhost:8000/health/detailed
```

**Checks:**
- ✅ Database connection
- 💾 Database size (1GB limit warning)
- 🕒 Data freshness
- 📊 Missing data (last 30 days)
- 📈 Table statistics

**Response:**
```json
{
  "overall_status": "warning",
  "summary": {
    "total_checks": 5,
    "healthy": 3,
    "warnings": 2,
    "critical": 0
  },
  "checks": [...],
  "recommendations": [
    {
      "severity": "warning",
      "message": "Some missing data detected",
      "action": "Run sync for affected symbols"
    }
  ]
}
```

#### POST /admin/sync-all-missing
Sync tất cả missing data cho các symbols active

```bash
curl -X POST http://localhost:8000/admin/sync-all-missing \
  -H "Content-Type: application/json" \
  -d '{
    "years_back": 1,
    "parallel": true,
    "max_workers": 2
  }'
```

**Parameters:**
- `years_back`: Số năm cần sync (default: 5)
- `parallel`: true/false (default: true)
- `max_workers`: 1-3 (default: 2, max 3 cho free tier)

**Response:**
```json
{
  "status": "completed",
  "summary": {
    "total_symbols": 50,
    "success": 48,
    "errors": 2,
    "total_records_inserted": 1234,
    "success_rate": "96.0%",
    "optimization": {
      "parallel": true,
      "max_workers": 2,
      "note": "Free tier optimized"
    }
  },
  "details": [...]
}
```

---

## 🔍 Quy trình xử lý chi tiết

### Kịch bản 1: Database off vài ngày

**Triệu chứng:**
- Không có data mới trong vài ngày
- Health check báo "Data is stale"

**Xử lý:**

1. **Xác định ngày bị thiếu:**
```bash
python scripts/check_missing_data.py --days 30
```

2. **Sync lại những ngày thiếu:**
```bash
./scripts/sync_missing_data.sh 1 sequential
```

3. **Verify:**
```bash
curl http://localhost:8000/health/detailed
```

### Kịch bản 2: Thiếu data cho vài symbols cụ thể

**Triệu chứng:**
- Check script báo một số symbols có CRITICAL/HIGH severity

**Xử lý:**

1. **Xác định symbols bị ảnh hưởng:**
```bash
python scripts/check_missing_data.py --output json > /tmp/report.json
# Review file JSON để tìm symbols với severity CRITICAL/HIGH
```

2. **Sync specific symbols:**
```bash
curl -X POST http://localhost:8000/admin/backfill \
  -H "Content-Type: application/json" \
  -d '{
    "symbols": ["ACB", "VCB", "HPG"],
    "from_date": "2025-10-01",
    "to_date": "2025-11-04",
    "parallel": false
  }'
```

3. **Verify lại:**
```bash
python scripts/check_missing_data.py --symbols ACB,VCB,HPG --days 30
```

### Kịch bản 3: Database gần đầy (> 90% capacity)

**Triệu chứng:**
- Health check báo database_size: WARNING hoặc CRITICAL
- Database > 900MB (limit 1GB cho free tier)

**Xử lý:**

1. **Check size chi tiết:**
```bash
# Connect to database
psql "postgres://app:PASS@api-trade-huongtr1112.b.aivencloud.com:22198/app?sslmode=require"

# Check table sizes
SELECT 
  schemaname,
  tablename,
  pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) AS size
FROM pg_tables
WHERE schemaname = 'vni'
ORDER BY pg_total_relation_size(schemaname||'.'||tablename) DESC;
```

2. **Archive/delete old data:**
```sql
-- Delete data older than 3 years
DELETE FROM vni.stock_data 
WHERE date < NOW() - INTERVAL '3 years';

-- Vacuum to reclaim space
VACUUM FULL vni.stock_data;
```

3. **Verify:**
```bash
curl http://localhost:8000/health/database?detailed=true
```

---

## ⚙️ Configuration

### Database Connection

File `.env`:
```
DATABASE_URL=postgres://app:PASS@api-trade-huongtr1112.b.aivencloud.com:22198/app?sslmode=require
```

### Sync Settings

File `app/settings.py`:
```python
DEFAULT_YEARS = 5          # Default years to sync
MAX_WORKERS = 3            # Max concurrent workers (free tier: max 3)
CHUNK_DAYS = 365           # Days per API call chunk
```

### Health Check Thresholds

File `app/services/db_health_monitor.py`:
```python
CRITICAL_STALE_DATA_DAYS = 5       # Alert if data older than 5 days
WARNING_STALE_DATA_DAYS = 2        # Warn if data older than 2 days
WARNING_LOW_COVERAGE_PCT = 80.0    # Warn if coverage < 80%
CRITICAL_LOW_COVERAGE_PCT = 50.0   # Alert if coverage < 50%
```

---

## 🚨 Troubleshooting

### Lỗi: Database connection failed

```bash
# Test connection
psql "postgres://app:PASS@api-trade-huongtr1112.b.aivencloud.com:22198/app?sslmode=require"

# Check DATABASE_URL in .env
cat .env | grep DATABASE_URL
```

### Lỗi: Sync quá chậm

**Nguyên nhân:** Free tier có 1 CPU, 1GB RAM

**Giải pháp:**
- Dùng sequential mode thay vì parallel
- Giảm max_workers xuống 1-2
- Sync từng batch nhỏ thay vì sync cả năm

```bash
# Sequential, safer
./scripts/sync_missing_data.sh 1 sequential

# Or sync specific date range
curl -X POST http://localhost:8000/admin/backfill \
  -H "Content-Type: application/json" \
  -d '{
    "from_date": "2025-10-01",
    "to_date": "2025-11-04",
    "parallel": false
  }'
```

### Lỗi: Script báo CRITICAL nhưng data đã có

**Nguyên nhân:** Data có thể bị lọc do validation (invalid data)

**Giải pháp:**
1. Check raw data trong database
2. Review validation logs
3. Adjust validation thresholds nếu cần

```sql
-- Check raw data
SELECT date, close, volume 
FROM vni.stock_data 
WHERE symbol = 'ACB' 
  AND date >= '2025-10-01'
ORDER BY date DESC
LIMIT 20;
```

---

## 📊 Monitoring & Maintenance

### Daily Health Check (Cron Job)

```bash
# Add to crontab
crontab -e

# Run health check daily at 9 AM
0 9 * * * curl http://localhost:8000/health/detailed > /var/log/stock-api-health-$(date +\%Y\%m\%d).log

# Run sync daily at 4 PM (after market close)
0 16 * * 1-5 /home/user/stock-api/scripts/sync_missing_data.sh 1 sequential
```

### Weekly Missing Data Report

```bash
# Generate weekly report every Monday 8 AM
0 8 * * 1 python /home/user/stock-api/scripts/check_missing_data.py --days 7 --save /var/log/missing-data-weekly.json
```

### Database Maintenance

```bash
# Monthly vacuum (first Sunday of month, 3 AM)
0 3 1-7 * 0 psql "$DATABASE_URL" -c "VACUUM ANALYZE vni.stock_data;"
```

---

## 📚 Tài liệu tham khảo

- [DB Health Guide](DB_HEALTH_GUIDE.md) - Chi tiết về health monitoring
- [API Documentation](API_DOCS.md) - Tất cả API endpoints
- [Sync Service Guide](DAILY_BATCH_API.md) - Chi tiết về sync service
- [Architecture](ARCHITECTURE_V2.md) - Kiến trúc hệ thống

---

## 🎯 Checklist khi database bị thiếu data

- [ ] 1. Chạy health check để đánh giá tổng quan
  ```bash
  curl http://localhost:8000/health/detailed
  ```

- [ ] 2. Chạy missing data analysis
  ```bash
  python scripts/check_missing_data.py --days 90
  ```

- [ ] 3. Review severity và affected symbols
  - Có bao nhiêu symbols CRITICAL?
  - Có bao nhiêu symbols HIGH?
  - Coverage percentage trung bình là bao nhiêu?

- [ ] 4. Sync missing data
  ```bash
  ./scripts/sync_missing_data.sh 1 sequential
  ```

- [ ] 5. Verify sau khi sync
  ```bash
  python scripts/check_missing_data.py --days 30
  curl http://localhost:8000/health/detailed
  ```

- [ ] 6. Document findings
  - Lưu report vào file
  - Note lại ngày bị thiếu
  - Lưu lại sync results

- [ ] 7. Cải thiện monitoring để tránh tái diễn
  - Setup cron jobs
  - Configure alerts
  - Monitor database size

---

**Last Updated:** 2025-11-04  
**Version:** 2.1  
**Status:** ✅ Ready to use
