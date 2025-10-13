# 🧠 Smart Batch-Today API - Context-Aware Sync

**Version**: 2.0 (Upgraded from simple batch-today)  
**Date**: 2025-10-13

---

## 🎯 Overview

API `/v1/sync/batch-today` giờ **THÔNG MINH** - tự động thay đổi behavior dựa trên giờ giao dịch:

| Thời gian | Mode | Sync gì? | Symbols từ đâu? | Mục đích |
|-----------|------|----------|-----------------|----------|
| **9:00-15:00** | 🕐 **INTRADAY** | Realtime prices | `stock_data_detail_config` | Live tracking |
| **>15:00** | 📊 **EOD** | Full OHLCV | `stock_config` | End-of-day data |

---

## 🕐 Mode 1: INTRADAY (Trading Hours)

### When?
- **Time**: 9:00 AM - 3:00 PM (giờ giao dịch HOSE)
- **Days**: Monday - Friday (trading days)

### What?
- Sync **realtime prices** cho priority symbols
- Update `stock_realtime_price` table
- Fast updates (< 10 seconds)

### Which Symbols?
Lấy từ `stock_data_detail_config`:
```sql
SELECT symbol FROM vni.stock_data_detail_config 
WHERE is_active = true AND enable_realtime = true
ORDER BY priority ASC;
```

**Example Priority Symbols**:
- VNM, VIC, TCB, VHM, HPG (blue chips)
- Configured in `stock_data_detail_config` table

### Data Fields
```json
{
  "last_price": 82500,
  "last_volume": 100,
  "last_time": "2025-10-13T10:30:15",
  "reference_price": 82000,
  "ceiling_price": 86100,
  "floor_price": 77900,
  "open_price": 82300,
  "high_price": 83000,
  "low_price": 82000,
  "total_volume": 1250000,
  "bid_price_1": 82400,
  "ask_price_1": 82500,
  "change_percent": 0.61
}
```

### Use Cases
- 📱 Real-time portfolio monitoring
- 🎯 Position tracking (watch list)
- 🔔 Price alerts
- 📊 Live dashboard updates

---

## 📊 Mode 2: EOD (After Market Close)

### When?
- **Time**: After 3:00 PM (market closed)
- **Days**: Monday - Friday (trading days)
- **Best time**: 15:30 (wait 30 min for data settlement)

### What?
- Sync **full OHLCV** data cho ALL symbols
- Update `stock_data` table
- Complete historical data (30-60 seconds)

### Which Symbols?
Lấy từ `stock_config`:
```sql
SELECT symbol FROM vni.stock_config 
WHERE is_active = true
ORDER BY symbol;
```

**Example**: ~70 symbols (all active stocks)

### Data Fields
```sql
symbol | date       | open  | high  | low   | close | volume     | value
-------|------------|-------|-------|-------|-------|------------|------------
VNM    | 2025-10-13 | 82300 | 83000 | 82000 | 82500 | 1250000    | 103275000000
```

### Use Cases
- 📈 Daily indicators calculation
- 🗂️ Historical backtesting
- 📊 Portfolio valuation
- 🔍 Technical analysis

---

## 🔄 API Usage

### Endpoint
```
GET /v1/sync/batch-today
```

### Request
```bash
curl http://localhost:8000/v1/sync/batch-today
```

### Response (INTRADAY Mode)
```json
{
  "status": "accepted",
  "message": "Smart sync started in background (INTRADAY mode)",
  "date": "2025-10-13",
  "time": "10:30:00",
  "mode": "INTRADAY",
  "scope": "Priority symbols (realtime)",
  "timestamp": "2025-10-13T10:30:00.123456",
  "note": "Check Telegram for completion notifications"
}
```

### Response (EOD Mode)
```json
{
  "status": "accepted",
  "message": "Smart sync started in background (EOD mode)",
  "date": "2025-10-13",
  "time": "18:12:10",
  "mode": "EOD",
  "scope": "All symbols (EOD)",
  "timestamp": "2025-10-13T18:12:10.892841",
  "note": "Check Telegram for completion notifications"
}
```

---

## ⏰ Recommended Cron Schedule

### Option 1: Intraday + EOD
```bash
# Intraday updates every 5 minutes during trading hours
*/5 9-14 * * 1-5 curl http://localhost:8000/v1/sync/batch-today >> /var/log/intraday-sync.log 2>&1

# EOD sync after market close
30 15 * * 1-5 curl http://localhost:8000/v1/sync/batch-today >> /var/log/eod-sync.log 2>&1
```

**Result**:
- 9:00-15:00: Realtime updates mỗi 5 phút (7 symbols)
- 15:30: Full EOD sync (70 symbols)

### Option 2: EOD Only (Simple)
```bash
# Just EOD sync (no intraday)
30 15 * * 1-5 curl http://localhost:8000/v1/sync/batch-today >> /var/log/eod-sync.log 2>&1
```

**Result**:
- 15:30: Full EOD sync once per day

### Option 3: High-Frequency Intraday
```bash
# Intraday every 1 minute for active trading
* 9-14 * * 1-5 curl http://localhost:8000/v1/sync/batch-today >> /var/log/intraday-sync.log 2>&1

# EOD sync
30 15 * * 1-5 curl http://localhost:8000/v1/sync/batch-today >> /var/log/eod-sync.log 2>&1
```

**Result**:
- 9:00-15:00: Realtime updates every minute
- 15:30: Full EOD sync

---

## 📊 Database Tables

### stock_data_detail_config (Priority Symbols)
```sql
CREATE TABLE vni.stock_data_detail_config (
    symbol VARCHAR(20) PRIMARY KEY,
    is_active BOOLEAN DEFAULT true,
    enable_intraday BOOLEAN DEFAULT true,
    enable_realtime BOOLEAN DEFAULT true,
    priority INTEGER DEFAULT 1,  -- Lower = higher priority
    notes TEXT,
    created_at TIMESTAMP,
    updated_at TIMESTAMP
);
```

**Add Priority Symbols**:
```sql
INSERT INTO vni.stock_data_detail_config (symbol, priority, notes, enable_realtime)
VALUES 
    ('VNM', 1, 'Vinamilk - Blue chip', true),
    ('VIC', 1, 'Vingroup - Blue chip', true),
    ('TCB', 1, 'Techcombank - Blue chip', true),
    ('VHM', 2, 'Vinhomes - Real estate', true),
    ('HPG', 2, 'Hoa Phat - Steel', true);
```

### stock_config (All Symbols)
```sql
-- Already exists with ~70 symbols
SELECT COUNT(*) FROM vni.stock_config WHERE is_active = true;
-- Returns: 70
```

### stock_realtime_price (Intraday Data)
```sql
CREATE TABLE vni.stock_realtime_price (
    symbol VARCHAR(20) PRIMARY KEY REFERENCES vni.stock_data_detail_config(symbol),
    last_price DECIMAL(18,2),
    last_volume BIGINT,
    last_time TIMESTAMP,
    reference_price DECIMAL(18,2),
    ceiling_price DECIMAL(18,2),
    floor_price DECIMAL(18,2),
    open_price DECIMAL(18,2),
    high_price DECIMAL(18,2),
    low_price DECIMAL(18,2),
    total_volume BIGINT,
    bid_price_1 DECIMAL(18,2),
    ask_price_1 DECIMAL(18,2),
    change_percent DECIMAL(10,4),
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### stock_data (EOD Historical)
```sql
-- Already exists
CREATE TABLE vni.stock_data (
    symbol VARCHAR(20),
    date DATE,
    open DECIMAL(18,2),
    high DECIMAL(18,2),
    low DECIMAL(18,2),
    close DECIMAL(18,2),
    volume BIGINT,
    value DECIMAL(24,2),
    PRIMARY KEY (symbol, date)
);
```

---

## 🔍 Query Examples

### Check Current Realtime Prices
```sql
SELECT 
    symbol,
    last_price,
    change_percent,
    total_volume,
    updated_at
FROM vni.stock_realtime_price
WHERE updated_at >= CURRENT_DATE
ORDER BY change_percent DESC;
```

### Check EOD Data for Today
```sql
SELECT 
    symbol,
    close,
    volume,
    (close - open) / open * 100 as change_pct
FROM vni.stock_data
WHERE date = CURRENT_DATE
ORDER BY volume DESC
LIMIT 10;
```

### Compare Intraday vs EOD
```sql
SELECT 
    r.symbol,
    r.last_price as current_price,
    d.close as eod_close,
    r.last_price - d.close as diff,
    r.updated_at as last_update
FROM vni.stock_realtime_price r
LEFT JOIN vni.stock_data d 
    ON r.symbol = d.symbol 
    AND d.date = CURRENT_DATE
WHERE r.updated_at >= CURRENT_DATE;
```

---

## 📱 Telegram Notifications

### INTRADAY Mode
```
📊 *Intraday Realtime Update*

🕐 Time: 10:30:00
📈 Market: OPEN
🎯 Mode: Realtime sync for priority symbols

_Updating live prices..._

✅ *Realtime Update Complete*

📊 Results:
  • Updated: 7/7 symbols
  • Errors: 0
  • Time: 10:30:15

💡 Next: Run again at market close (15:30) for EOD data
```

### EOD Mode
```
📅 *EOD Batch Sync Started*

📆 Date: 2025-10-13
🕐 Time: 15:30:00
📈 Market: CLOSED
⚡ Mode: Full EOD sync (all symbols)

_Syncing end-of-day data..._

✅ *EOD Sync Completed*

📊 Results:
  • Success: 70/70
  • Records: 70
  • Success Rate: 100.0%
  • Errors: 0

📅 Date: 2025-10-13
```

---

## 🧪 Testing

### Test INTRADAY Mode (9:00-15:00)
```bash
# During trading hours
curl http://localhost:8000/v1/sync/batch-today

# Expected response:
# "mode": "INTRADAY"
# "scope": "Priority symbols (realtime)"

# Check realtime prices
psql "postgres://..." -c "
  SELECT symbol, last_price, change_percent, updated_at 
  FROM vni.stock_realtime_price 
  WHERE updated_at >= CURRENT_TIMESTAMP - INTERVAL '5 minutes'
  ORDER BY updated_at DESC;
"
```

### Test EOD Mode (>15:00)
```bash
# After market close
curl http://localhost:8000/v1/sync/batch-today

# Expected response:
# "mode": "EOD"
# "scope": "All symbols (EOD)"

# Check EOD data
psql "postgres://..." -c "
  SELECT symbol, close, volume 
  FROM vni.stock_data 
  WHERE date = CURRENT_DATE 
  ORDER BY volume DESC 
  LIMIT 10;
"
```

---

## ⚡ Performance

### INTRADAY Mode
| Metric | Value |
|--------|-------|
| Symbols | 7 (priority only) |
| API Calls | 7 (1 per symbol) |
| Duration | 5-10 seconds |
| Table | `stock_realtime_price` |
| Updates | UPSERT (1 row per symbol) |

### EOD Mode
| Metric | Value |
|--------|-------|
| Symbols | 70 (all active) |
| API Calls | 70 (1 per symbol) |
| Duration | 30-60 seconds |
| Table | `stock_data` |
| Inserts | 70 rows (1 per symbol) |

---

## 🎯 Benefits

### 1. Context-Aware ✅
- Tự động switch mode dựa trên giờ
- Không cần 2 API riêng biệt
- Smart behavior

### 2. Optimized for PostgreSQL 1GB ✅
- INTRADAY: Only 7 symbols (light)
- EOD: Batch insert 70 rows (efficient)
- No excessive load

### 3. Cost-Effective ✅
- INTRADAY: 7 API calls (vs 70)
- Minimal vnstock API usage
- Focus on important symbols

### 4. Flexible ✅
- Add more priority symbols easily
- Adjust cron schedule per need
- EOD-only mode if no intraday needed

---

## 🔧 Configuration

### Add More Priority Symbols
```sql
INSERT INTO vni.stock_data_detail_config 
(symbol, priority, notes, enable_realtime)
VALUES 
    ('FPT', 2, 'FPT Corp - Tech', true),
    ('MWG', 3, 'Mobile World - Retail', true);
```

### Disable Realtime for Symbol
```sql
UPDATE vni.stock_data_detail_config 
SET enable_realtime = false 
WHERE symbol = 'VNM';
```

### Change Priority
```sql
UPDATE vni.stock_data_detail_config 
SET priority = 1 
WHERE symbol = 'FPT';
```

---

## 🚨 Troubleshooting

### Issue: Always EOD mode even during trading hours
**Cause**: System time wrong or timezone issue  
**Solution**: Check `date` command, verify timezone Asia/Ho_Chi_Minh

### Issue: No realtime data for priority symbols
**Cause**: `enable_realtime = false` or symbols not in config  
**Solution**: 
```sql
SELECT symbol, enable_realtime 
FROM vni.stock_data_detail_config 
WHERE is_active = true;
```

### Issue: INTRADAY mode too slow
**Cause**: Too many priority symbols  
**Solution**: Reduce to top 5-10 symbols, adjust priority

---

## 📚 Related APIs

- **GET /v1/sync/batch-daily**: 90-day backfill
- **POST /intraday/sync**: Manual intraday sync
- **POST /intraday/realtime/sync**: Batch realtime sync
- **POST /v1/indicators/calculate-daily**: Calculate indicators

---

## 🎓 Architecture Principles

✅ **Context-Aware**: Behavior adapts to trading hours  
✅ **Single Responsibility**: One endpoint, smart routing  
✅ **Config-Driven**: Symbol lists from database  
✅ **Stateless**: No session state  
✅ **Optimized**: Minimal load on 1GB PostgreSQL  
✅ **Observable**: Telegram notifications per mode  
✅ **Reproducible**: Same time = same behavior  

---

**Status**: ✅ **PRODUCTION READY**  
**Upgrade**: v1.0 → v2.0 (Context-Aware)  
**Date**: 2025-10-13  
