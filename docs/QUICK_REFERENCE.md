# 📋 Quick Reference - Stock API Endpoints

## 🔄 Sync APIs (Data Fetching)

### GET /v1/sync/batch-today ⚡ NEW
**Sync TODAY's stock data (fastest for EOD updates)**
```bash
curl http://localhost:8000/v1/sync/batch-today
```
- **Speed**: 30-60 seconds
- **Data**: Today only (70 symbols × 1 day)
- **Use**: Daily EOD update (15:45)
- **Cron**: `45 15 * * 1-5 /path/to/daily-sync-wrapper.sh`

### GET /v1/sync/batch-daily
**Sync 90 days of stock data (for backfill)**
```bash
curl http://localhost:8000/v1/sync/batch-daily
```
- **Speed**: 3-5 minutes
- **Data**: Last 90 days (70 symbols × 90 days)
- **Use**: Initial load, weekly backfill
- **Cron**: `0 2 * * 0 curl ...` (Sunday 02:00)

---

## 📊 Indicators APIs (Calculation)

### POST /v1/indicators/calculate-daily
**Calculate indicators for TODAY**
```bash
curl -X POST http://localhost:8000/v1/indicators/calculate-daily
```
- **Speed**: 2-3 minutes
- **Indicators**: 35 technical indicators
- **Symbols**: All from stock_config
- **Use**: After daily sync (16:00)
- **Cron**: `0 16 * * 1-5 curl -X POST ...`

### POST /v1/indicators/backdate
**Recalculate indicators for date range**
```bash
curl -X POST http://localhost:8000/v1/indicators/backdate \
  -H "Content-Type: application/json" \
  -d '{
    "start_date": "2024-01-01",
    "end_date": "2024-01-31",
    "symbols": ["VNM", "VIC"]
  }'
```
- **Speed**: Depends on range
- **Use**: Fix historical data, initial backdate

---

## 🔍 Query API

### GET /v1/indicators/query
**Query indicator values**
```bash
curl "http://localhost:8000/v1/indicators/query?symbol=VNM&start_date=2024-01-01&end_date=2024-01-10&indicators=RSI_14,MACD_Signal"
```

Parameters:
- `symbol` (required): Stock symbol
- `start_date` (required): YYYY-MM-DD
- `end_date` (required): YYYY-MM-DD
- `indicators` (optional): Comma-separated list

---

## 🏥 Health Check

### GET /health
```bash
curl http://localhost:8000/health
```
Response: `{"status": "ok"}`

---

## ⏰ Daily Workflow

### Recommended Schedule (Vietnam Time)
```
15:30 - Market closes
15:45 - batch-today (sync today's data) [30-60 sec]
16:00 - calculate-daily (compute indicators) [2-3 min]
16:03 - ✅ Ready for queries
```

### Cron Jobs
```bash
# Daily EOD sync (Mon-Fri 15:45)
45 15 * * 1-5 /home/huongtn/git/stock-api/scripts/daily-sync-wrapper.sh >> /var/log/stock-sync-daily.log 2>&1

# Daily indicators (Mon-Fri 16:00)
0 16 * * 1-5 curl -s -X POST http://localhost:8000/v1/indicators/calculate-daily >> /var/log/stock-indicators.log 2>&1

# Weekly backfill (Sun 02:00)
0 2 * * 0 curl -s http://localhost:8000/v1/sync/batch-daily >> /var/log/stock-sync-weekly.log 2>&1
```

---

## 🛠️ Scripts

### Daily Sync Wrapper
```bash
/home/huongtn/git/stock-api/scripts/daily-sync-wrapper.sh
```
Features: Health check, retry logic, colored logs

### Backdate 3 Years
```bash
./scripts/backdate_3years.sh --auto --batch 60
```
Features: Progress bar, error handling, safe batching

### Test Scripts
```bash
# Test with 10 stocks
./scripts/test_10stocks.sh

# Test backdate wrapper
./scripts/test_backdate.sh
```

---

## 📦 Database Tables

### vni.stock_data
Raw stock price data
```sql
symbol | date | open | high | low | close | volume | value
```

### vni.stock_config
List of symbols to track
```sql
symbol | is_active | created_at | updated_at
```

### vni.indicator_values (Vertical Format)
All indicator values
```sql
symbol | date | indicator_name | value_numeric | value_text
```

**35 Indicators Available**:
- Trend: SMA_20, EMA_12, MACD, ADX
- Momentum: RSI_14, Stochastic, CCI
- Volatility: BBands, ATR, Keltner
- Volume: OBV, MFI, VWAP
- Ichimoku: Tenkan, Kijun, Senkou A/B

---

## 🔍 Useful Queries

### Check latest sync
```sql
SELECT DISTINCT date FROM vni.stock_data ORDER BY date DESC LIMIT 5;
```

### Count today's data
```sql
SELECT COUNT(DISTINCT symbol) FROM vni.stock_data WHERE date = CURRENT_DATE;
```

### Check indicators for symbol
```sql
SELECT indicator_name, value_numeric, date 
FROM vni.indicator_values 
WHERE symbol = 'VNM' AND date = CURRENT_DATE
ORDER BY indicator_name;
```

### Find missing data
```sql
SELECT date, COUNT(DISTINCT symbol) as num_symbols
FROM vni.stock_data
WHERE date >= CURRENT_DATE - INTERVAL '7 days'
GROUP BY date
ORDER BY date DESC;
```

---

## 📱 Telegram Notifications

### Sync completion
```
✅ Stock sync completed
Synced: 70 symbols
Date: 2025-10-13
Duration: 45 seconds
```

### Indicators completion
```
✅ Indicators calculated
Symbols: 70
Indicators: 35
Duration: 2 minutes
```

### Errors
```
🚨 Sync failed for 3 symbols:
- ABC (timeout)
- XYZ (no data)
- DEF (API error)
```

---

## 🚨 Troubleshooting

### No data for today?
→ Check if today is trading day (Mon-Fri, not holiday)

### API returns 404?
→ Server needs restart: `sudo systemctl restart stock-api`

### Partial data?
→ Run sync again (UPSERT won't duplicate)

### Slow queries?
→ Add indexes on (symbol, date, indicator_name)

### Cron not running?
→ Check `sudo systemctl status cron`

### Wrapper script fails?
→ Install jq: `sudo apt-get install jq`

---

## 📚 Documentation Files

- **BATCH_TODAY_API.md** - New batch-today API guide
- **BATCH_TODAY_SUMMARY.md** - Implementation summary
- **CRON_SETUP.md** - Cron job configuration
- **BACKDATE_READY.md** - Backdate script guide
- **BACKDATE_FIX.md** - SQL fix documentation

---

## 🎯 Quick Start

### 1. Manual Daily Update
```bash
# Sync today's data
curl http://localhost:8000/v1/sync/batch-today

# Wait 1 minute

# Calculate indicators
curl -X POST http://localhost:8000/v1/indicators/calculate-daily

# Wait 2 minutes

# Query results
curl "http://localhost:8000/v1/indicators/query?symbol=VNM&start_date=2025-10-13&end_date=2025-10-13&indicators=RSI_14,MACD"
```

### 2. Setup Automation
```bash
# Install jq
sudo apt-get install -y jq

# Make script executable
chmod +x /home/huongtn/git/stock-api/scripts/daily-sync-wrapper.sh

# Add to crontab
crontab -e
# Add: 45 15 * * 1-5 /home/huongtn/git/stock-api/scripts/daily-sync-wrapper.sh >> /var/log/stock-sync-daily.log 2>&1
```

### 3. Monitor
```bash
# Check logs
tail -f /var/log/stock-sync-daily.log

# Check database
psql "postgres://..." -c "SELECT COUNT(*) FROM vni.stock_data WHERE date = CURRENT_DATE;"

# Check Telegram
# Should receive notification within 1-2 minutes
```

---

**Last Updated**: 2025-10-13  
**Version**: 1.0  
**Status**: Production Ready ✅
