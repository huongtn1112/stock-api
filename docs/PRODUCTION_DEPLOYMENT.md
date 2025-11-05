# 🚀 Production Deployment Guide - Intraday Data Collection

## 📋 Overview

Hướng dẫn setup tự động thu thập dữ liệu intraday (tick-by-tick) hàng ngày.

---

## ⚠️ QUAN TRỌNG - Giới hạn của vnstock

**vnstock CHỈ cung cấp intraday data cho NGÀY HÔM NAY.**

- ✅ CÓ THỂ: Lấy tick data của ngày hiện tại
- ❌ KHÔNG THỂ: Lấy tick data của ngày hôm qua hoặc các ngày trước đó

➡️ **Giải pháp**: Phải chạy sync HÀNG NGÀY vào cuối giờ giao dịch (15:15).

---

## 🔧 Setup Automated Daily Sync

### Bước 1: Verify Scripts

```bash
# Check scripts exist
ls -la /home/huongtn/git/stock-api/*.sh

# Should see:
# - sync_daily_intraday.sh (executable)
# - test_intraday.sh (executable)
```

### Bước 2: Test Script Manually

```bash
# Test during trading hours (9:00-15:00)
cd /home/huongtn/git/stock-api
./test_intraday.sh

# Check log
tail -f intraday_test_*.log
```

### Bước 3: Setup Cron Job

```bash
# Edit crontab
crontab -e

# Add this line (runs at 15:15 every weekday)
15 15 * * 1-5 /home/huongtn/git/stock-api/sync_daily_intraday.sh

# Verify crontab
crontab -l
```

### Bước 4: Configure Database Symbols

```sql
-- Add symbols you want to track
INSERT INTO vni.stock_data_detail_config 
(symbol, is_active, enable_intraday, enable_realtime, priority, notes)
VALUES 
-- Top priority stocks (liquid, high volume)
('HPG', true, true, true, 100, 'Hoa Phat Steel - Very liquid'),
('VCB', true, true, true, 95, 'Vietcombank - Very liquid'),
('VHM', true, true, true, 90, 'Vinhomes - Very liquid'),
('VNM', true, true, true, 85, 'Vinamilk - Very liquid'),
('MSN', true, true, true, 80, 'Masan Group - Liquid'),
('VIC', true, true, true, 80, 'Vingroup - Liquid'),
('FPT', true, true, true, 75, 'FPT Corporation - Liquid'),
('MWG', true, true, true, 75, 'Mobile World - Liquid'),
('VRE', true, true, true, 70, 'Vincom Retail - Liquid'),
('CTG', true, true, true, 70, 'VietinBank - Liquid'),

-- Medium priority (moderate volume)
('SSI', true, true, false, 50, 'SSI Securities'),
('VCI', true, true, false, 50, 'VCI Securities'),
('TCB', true, true, false, 50, 'Techcombank'),
('MBB', true, true, false, 50, 'MB Bank'),

-- Lower priority (smaller volume but still tracked)
('ACB', true, true, false, 30, 'Asia Commercial Bank'),
('HDB', true, true, false, 30, 'HDBank'),
('TPB', true, true, false, 30, 'TPBank')
ON CONFLICT (symbol) DO UPDATE SET
    is_active = EXCLUDED.is_active,
    enable_intraday = EXCLUDED.enable_intraday,
    enable_realtime = EXCLUDED.enable_realtime,
    priority = EXCLUDED.priority,
    notes = EXCLUDED.notes,
    updated_at = CURRENT_TIMESTAMP;

-- Verify
SELECT symbol, is_active, enable_intraday, priority 
FROM vni.stock_data_detail_config 
WHERE enable_intraday = true
ORDER BY priority DESC, symbol;
```

---

## 📊 Monitoring & Maintenance

### Daily Checks

```bash
# 1. Check today's sync log
tail -100 /home/huongtn/git/stock-api/logs/intraday_sync_$(date +%Y%m%d).log

# 2. Verify data in database
psql "$DATABASE_URL" -c "
SELECT 
    COUNT(DISTINCT symbol) as symbols,
    COUNT(*) as total_ticks,
    MIN(trade_time) as first_tick,
    MAX(trade_time) as last_tick,
    SUM(volume) as total_volume
FROM vni.stock_data_detail 
WHERE DATE(trade_time) = CURRENT_DATE;
"

# 3. Check for errors
psql "$DATABASE_URL" -c "
SELECT symbol, status, records_count, error_message 
FROM vni.sync_log 
WHERE sync_type = 'intraday' 
  AND sync_date = CURRENT_DATE 
ORDER BY created_at DESC;
"
```

### Weekly Checks

```bash
# Check data coverage for the week
psql "$DATABASE_URL" -c "
SELECT 
    DATE(trade_time) as trade_date,
    COUNT(DISTINCT symbol) as symbols_count,
    COUNT(*) as total_ticks,
    SUM(volume) as total_volume
FROM vni.stock_data_detail 
WHERE trade_time >= CURRENT_DATE - INTERVAL '7 days'
GROUP BY DATE(trade_time)
ORDER BY trade_date DESC;
"
```

---

## 🐛 Troubleshooting

### Problem 1: No Data Collected

```bash
# Check if server is running
curl http://localhost:8000/health

# Check cron logs
grep CRON /var/log/syslog | tail -20

# Manually run sync script
cd /home/huongtn/git/stock-api
./sync_daily_intraday.sh

# Check for errors
tail -100 logs/intraday_sync_*.log
```

### Problem 2: Low Record Counts

```sql
-- Check which symbols have low counts
SELECT 
    symbol,
    COUNT(*) as tick_count,
    MIN(trade_time) as first_tick,
    MAX(trade_time) as last_tick
FROM vni.stock_data_detail
WHERE DATE(trade_time) = CURRENT_DATE
GROUP BY symbol
HAVING COUNT(*) < 500  -- Suspicious if < 500 ticks
ORDER BY tick_count;
```

**Possible causes:**
- Script ran too early (before market close)
- Symbol had low trading activity
- vnstock API issues
- Rate limiting triggered

**Solution:**
```bash
# Re-run sync for specific symbol
curl -X POST "http://localhost:8000/intraday/sync/HPG"

# Or run full sync again
./sync_daily_intraday.sh
```

### Problem 3: Rate Limit Errors

```bash
# Check rate limiter settings
grep "rate_limiter" /home/huongtn/git/stock-api/app/services/rate_limiter.py

# Current settings:
# - intraday_rate_limiter: 5 requests / 60 seconds
# - min_interval: 5 seconds

# If still hitting limits, increase delay in sync script:
# Change sleep 6 → sleep 10
```

### Problem 4: Cron Not Running

```bash
# Check if cron daemon is running
systemctl status cron

# Check cron logs
journalctl -u cron -n 50

# Verify crontab syntax
crontab -l

# Test with a simple cron job first
*/5 * * * * echo "Cron test $(date)" >> /tmp/cron_test.log
```

---

## 📈 Expected Results

### Typical Trading Day

```json
{
  "symbol": "HPG",
  "trade_date": "2025-10-14",
  "status": "success",
  "records_count": 4823,  // Liquid stocks: 2000-6000 ticks
  "message": "Successfully synced 4823 tick records"
}

{
  "symbol": "SSI",
  "trade_date": "2025-10-14",
  "status": "success",
  "records_count": 1245,  // Medium stocks: 500-2000 ticks
  "message": "Successfully synced 1245 tick records"
}
```

### Database Check

```sql
-- Expected distribution for HPG
SELECT 
    EXTRACT(HOUR FROM trade_time) as hour,
    COUNT(*) as tick_count,
    SUM(volume) as volume
FROM vni.stock_data_detail
WHERE symbol = 'HPG' 
  AND DATE(trade_time) = '2025-10-14'
GROUP BY EXTRACT(HOUR FROM trade_time)
ORDER BY hour;

-- Expected output:
-- hour | tick_count | volume
-- 9    | 1200       | 3,500,000  (Opening auction - high activity)
-- 10   | 800        | 1,200,000
-- 11   | 600        | 800,000
-- 12   | 100        | 50,000     (Lunch break)
-- 13   | 500        | 600,000
-- 14   | 1400       | 2,800,000  (Closing - high activity)
```

---

## 🎯 Best Practices

### DO's ✅

1. **Run sync at 15:15** - After market close, ensures complete data
2. **Monitor daily** - Check logs and database every day
3. **Set up alerts** - Get notified of sync failures
4. **Backup database** - Daily backup of vni schema
5. **Keep logs** - Rotate logs weekly, keep 1 month

### DON'Ts ❌

1. **Don't sync historical dates** - vnstock doesn't support it
2. **Don't sync too frequently** - Respect rate limits (6s interval)
3. **Don't ignore errors** - Check sync_log table daily
4. **Don't overflow database** - Set up data retention policy
5. **Don't run during maintenance** - Pause cron during server updates

---

## 📅 Recommended Schedule

```bash
# Crontab configuration
SHELL=/bin/bash
PATH=/usr/local/sbin:/usr/local/bin:/sbin:/bin:/usr/sbin:/usr/bin

# Daily intraday sync (weekdays only)
15 15 * * 1-5 /home/huongtn/git/stock-api/sync_daily_intraday.sh

# Daily health check (morning before market)
0 8 * * 1-5 curl -s http://localhost:8000/health | logger -t stock-api

# Weekly database cleanup (Sunday night)
0 23 * * 0 psql $DATABASE_URL -c "DELETE FROM vni.stock_data_detail WHERE trade_time < NOW() - INTERVAL '90 days';"

# Weekly backup (Sunday night)
30 23 * * 0 pg_dump $DATABASE_URL --schema=vni --table=stock_data_detail | gzip > /backups/intraday_$(date +\%Y\%m\%d).sql.gz
```

---

## 📞 Support & Questions

### Common Questions

**Q: Tại sao không lấy được data ngày hôm qua?**  
A: vnstock API limitation - chỉ support data ngày hiện tại.

**Q: Cần bao nhiêu disk space?**  
A: ~10-20 MB/ngày cho 20 symbols. 1 năm ~5-7 GB.

**Q: Có thể tăng số symbols tracking không?**  
A: Có, nhưng phải tăng delay giữa requests để tránh rate limit.

**Q: Realtime price có cần sync riêng không?**  
A: Không, nếu chỉ cần end-of-day data thì intraday sync là đủ.

**Q: Làm sao để xóa dữ liệu test?**  
A: `DELETE FROM vni.stock_data_detail WHERE DATE(trade_time) < CURRENT_DATE;`

---

## ✅ Deployment Checklist

- [ ] Migration SQL đã chạy (`002_add_intraday_tables.sql`)
- [ ] Symbols đã được config trong `stock_data_detail_config`
- [ ] Scripts có quyền execute (`chmod +x *.sh`)
- [ ] Cron job đã được thêm (`crontab -e`)
- [ ] API server đang chạy (`curl http://localhost:8000/health`)
- [ ] Test script chạy thành công (`./test_intraday.sh`)
- [ ] Log directory tồn tại (`mkdir -p logs`)
- [ ] Database connection OK (`psql $DATABASE_URL -c "SELECT 1;"`)
- [ ] Rate limiter config OK (check `rate_limiter.py`)
- [ ] Monitoring setup (optional but recommended)

---

**Deployment Status**: ✅ READY FOR PRODUCTION

**Last Updated**: October 11, 2025

**Maintainer**: Stock API Team
