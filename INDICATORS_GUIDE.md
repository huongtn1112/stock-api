# 📊 Technical Indicators System - Complete Guide

## 🎯 Overview

Hệ thống tính toán **35 chỉ báo kỹ thuật** cho thị trường chứng khoán Việt Nam với kiến trúc **VERTICAL FORMAT** tối ưu cho PostgreSQL 1GB RAM.

### ✅ Key Features

- **35 Technical Indicators**: Optimized from 50 to reduce storage by 30%
- **Vertical Storage Format**: Dễ dàng thêm indicator mới mà không ALTER TABLE
- **Smart Storage**: Chỉ lưu NOT NULL values (tiết kiệm ~20-30% dung lượng)
- **Auto Stock Config**: Tự động load danh sách cổ phiếu từ `vni.stock_config`
- **3 Years Backdate**: Hỗ trợ tính lại tới 3 năm dữ liệu lịch sử
- **UPSERT Support**: An toàn khi chạy lại nhiều lần

---

## 📈 35 Technical Indicators

### 1️⃣ Trend Indicators (5)

| Indicator | Type | Parameters | Mô tả |
|-----------|------|------------|-------|
| `ema_20` | Exponential MA | length=20 | EMA ngắn hạn |
| `ema_50` | Exponential MA | length=50 | EMA trung hạn |
| `sma_20` | Simple MA | length=20 | SMA ngắn hạn |
| `sma_50` | Simple MA | length=50 | SMA trung hạn |
| `sma_200` | Simple MA | length=200 | SMA dài hạn (long-term trend) |

### 2️⃣ Momentum Indicators (7)

| Indicator | Type | Parameters | Mô tả |
|-----------|------|------------|-------|
| `rsi_14` | RSI | length=14 | Relative Strength Index |
| `macd` | MACD | 12,26,9 | MACD line |
| `macd_signal` | MACD | 12,26,9 | Signal line |
| `macd_histogram` | MACD | 12,26,9 | Histogram |
| `stoch_k` | Stochastic | 14,3,3 | %K line |
| `stoch_d` | Stochastic | 14,3,3 | %D line |
| `cci_20` | CCI | length=20 | Commodity Channel Index |

### 3️⃣ Volatility Indicators (4)

| Indicator | Type | Parameters | Mô tả |
|-----------|------|------------|-------|
| `atr_14` | ATR | length=14 | Average True Range |
| `bb_upper` | Bollinger | 20,2 | Upper band |
| `bb_middle` | Bollinger | 20,2 | Middle band (SMA) |
| `bb_lower` | Bollinger | 20,2 | Lower band |

### 4️⃣ Ichimoku Cloud (4)

| Indicator | Type | Parameters | Mô tả |
|-----------|------|------------|-------|
| `ichimoku_conv` | Ichimoku | 9,26,52 | Conversion line (Tenkan-sen) |
| `ichimoku_base` | Ichimoku | 9,26,52 | Base line (Kijun-sen) |
| `ichimoku_span_a` | Ichimoku | 9,26,52 | Leading Span A (Senkou A) |
| `ichimoku_span_b` | Ichimoku | 9,26,52 | Leading Span B (Senkou B) |

### 5️⃣ SuperTrend (2)

| Indicator | Type | Parameters | Mô tả |
|-----------|------|------------|-------|
| `supertrend` | SuperTrend | 10,3 | SuperTrend value |
| `supertrend_direction` | SuperTrend | 10,3 | Trend direction (1/-1) |

### 6️⃣ Volume Indicators (5)

| Indicator | Type | Parameters | Mô tả |
|-----------|------|------------|-------|
| `obv` | OBV | - | On-Balance Volume |
| `vwap` | VWAP | - | Volume-Weighted Average Price |
| `mfi_14` | MFI | length=14 | Money Flow Index |
| `cmf_20` | CMF | length=20 | Chaikin Money Flow |
| `volume_ratio` | Custom | length=20 | Volume / SMA(Volume) * 100 |

### 7️⃣ ADX System (3)

| Indicator | Type | Parameters | Mô tả |
|-----------|------|------------|-------|
| `adx_14` | ADX | length=14 | Average Directional Index |
| `di_plus` | ADX | length=14 | +DI (Positive Directional) |
| `di_minus` | ADX | length=14 | -DI (Negative Directional) |

### 8️⃣ Support/Resistance (2)

| Indicator | Type | Parameters | Mô tả |
|-----------|------|------------|-------|
| `support_level` | Rolling Min | lookback=20 | Support level (20-day low) |
| `resistance_level` | Rolling Max | lookback=20 | Resistance level (20-day high) |

### 9️⃣ Composite Signals (3)

| Indicator | Type | Range | Mô tả |
|-----------|------|-------|-------|
| `trend_strength` | Composite | 0-100 | Trend strength score |
| `signal_confidence` | Composite | 0-100 | Signal confidence score |
| `risk_level` | Composite | 0-100 | Risk assessment (higher = riskier) |

---

## 🔧 API Endpoints

### 1. Daily Calculation (Hàng ngày)

**Endpoint:** `GET /indicators/calculate-daily`

**Mục đích:** Tính chỉ báo cho ngày hôm nay (hoặc ngày chỉ định) cho TẤT CẢ cổ phiếu trong `stock_config`.

**Parameters:**

| Param | Type | Required | Default | Mô tả |
|-------|------|----------|---------|-------|
| `symbols` | string | ❌ | ALL active | Danh sách symbols (VD: "VCB,MBB,HPG") |
| `target_date` | string | ❌ | today | Ngày tính (YYYY-MM-DD) |

**Examples:**

```bash
# 1. Tính TẤT CẢ cổ phiếu active cho hôm nay (RECOMMENDED)
curl "http://localhost:8000/indicators/calculate-daily"

# 2. Tính cho ngày cụ thể
curl "http://localhost:8000/indicators/calculate-daily?target_date=2025-10-13"

# 3. Tính cho symbols cụ thể (testing)
curl "http://localhost:8000/indicators/calculate-daily?symbols=VCB,MBB"
```

**Response:**

```json
{
  "status": "success",
  "message": "Daily indicator calculation completed",
  "results": {
    "date": "2025-10-13",
    "total_symbols": 92,
    "success": 92,
    "failed": 0,
    "total_duration": 37.02,
    "details": {
      "VCB": {
        "status": "success",
        "records": 35,
        "duration": 0.24
      },
      "...": "..."
    }
  }
}
```

**Cron Job Setup:**

```bash
# Chạy hàng ngày lúc 18:00 (sau giờ đóng cửa thị trường)
0 18 * * 1-5 curl "http://localhost:8000/indicators/calculate-daily"
```

---

### 2. Backdate (Tính lại lịch sử)

**Endpoint:** `GET /indicators/backdate`

**Mục đích:** Tính lại chỉ báo cho khoảng thời gian (OVERWRITE data cũ).

**Parameters:**

| Param | Type | Required | Default | Mô tả |
|-------|------|----------|---------|-------|
| `symbols` | string | ❌ | ALL active | Danh sách symbols |
| `from_date` | string | ❌ | auto | Ngày bắt đầu (YYYY-MM-DD) |
| `to_date` | string | ❌ | today | Ngày kết thúc (YYYY-MM-DD) |
| `lookback_days` | int | ❌ | 1095 (3yr) | Số ngày quay lại nếu không có from_date |

**Examples:**

```bash
# 1. Backdate 3 NĂM cho TẤT CẢ cổ phiếu (INITIAL SETUP)
curl "http://localhost:8000/indicators/backdate"

# 2. Backdate 90 ngày
curl "http://localhost:8000/indicators/backdate?lookback_days=90"

# 3. Backdate date range cụ thể
curl "http://localhost:8000/indicators/backdate?from_date=2024-01-01&to_date=2024-12-31"

# 4. Backdate symbols cụ thể
curl "http://localhost:8000/indicators/backdate?symbols=VCB,MBB&lookback_days=180"
```

**Response:**

```json
{
  "status": "success",
  "message": "Backdate calculation completed",
  "results": {
    "from_date": "2022-10-14",
    "to_date": "2025-10-13",
    "total_symbols": 92,
    "success": 90,
    "failed": 2,
    "total_duration": 1847.23,
    "details": {
      "VCB": {
        "status": "success",
        "records": 735,
        "duration": 12.45
      },
      "...": "..."
    }
  }
}
```

**⚠️ Performance Notes:**

- 3 năm × 92 symbols = **~30-60 phút**
- Chạy lúc off-peak hours
- Monitor PostgreSQL RAM (1GB limit)
- Recommended: Chạy theo batch (10-20 symbols/lần)

---

### 3. Query Indicators

**Endpoint:** `GET /indicators/{symbol}`

**Mục đích:** Lấy chỉ báo đã tính cho một cổ phiếu.

**Parameters:**

| Param | Type | Required | Default | Mô tả |
|-------|------|----------|---------|-------|
| `symbol` | path | ✅ | - | Mã cổ phiếu (VD: VCB) |
| `from_date` | string | ❌ | - | Lọc từ ngày |
| `to_date` | string | ❌ | - | Lọc đến ngày |
| `limit` | int | ❌ | 100 | Giới hạn số records |

**Examples:**

```bash
# 1. Lấy 100 records mới nhất
curl "http://localhost:8000/indicators/VCB"

# 2. Lấy 30 records mới nhất
curl "http://localhost:8000/indicators/VCB?limit=30"

# 3. Lọc theo date range
curl "http://localhost:8000/indicators/VCB?from_date=2025-10-01&to_date=2025-10-13"
```

**Response:**

```json
{
  "symbol": "VCB",
  "count": 10,
  "indicators": [
    {
      "date": "2025-10-10",
      "ema_20": 63.45,
      "ema_50": 64.23,
      "rsi_14": 45.67,
      "macd": 0.234,
      "bb_upper": 65.56,
      "bb_middle": 63.04,
      "bb_lower": 60.51,
      "adx_14": 18.72,
      "trend_strength": 62.5,
      "risk_level": 35.2,
      "...": "..."
    }
  ]
}
```

---

## 🗄️ Database Schema

### Vertical Format Design

```sql
CREATE TABLE vni.indicator_values (
    id SERIAL PRIMARY KEY,
    symbol VARCHAR(10) NOT NULL,
    date DATE NOT NULL,
    indicator_name VARCHAR(50) NOT NULL,
    value_numeric NUMERIC(20,6),
    value_text TEXT,
    calculated_at TIMESTAMP DEFAULT NOW(),
    
    CONSTRAINT uq_indicator_values 
        UNIQUE (symbol, date, indicator_name)
);

-- Indexes for performance
CREATE INDEX idx_indicator_values_symbol ON vni.indicator_values(symbol);
CREATE INDEX idx_indicator_values_date ON vni.indicator_values(date);
CREATE INDEX idx_indicator_values_name ON vni.indicator_values(indicator_name);
CREATE INDEX idx_indicator_values_composite 
    ON vni.indicator_values(symbol, date DESC);
```

### Storage Optimization

**Wide Format (Old):**
```
VCB | 2025-10-13 | ema_20=63.45 | ema_50=64.23 | rsi_14=45.67 | ... (50 columns)
```
❌ Cần ALTER TABLE để thêm indicator mới
❌ Lưu cả NULL values

**Vertical Format (Current):**
```
VCB | 2025-10-13 | ema_20    | 63.45
VCB | 2025-10-13 | ema_50    | 64.23
VCB | 2025-10-13 | rsi_14    | 45.67
```
✅ Thêm indicator = INSERT rows mới
✅ Chỉ lưu NOT NULL (tiết kiệm ~30%)
✅ Easy to query specific indicators

### Sample Queries

```sql
-- 1. Lấy RSI cho VCB trong 30 ngày
SELECT date, value_numeric as rsi
FROM vni.indicator_values
WHERE symbol = 'VCB' 
  AND indicator_name = 'rsi_14'
  AND date >= CURRENT_DATE - 30
ORDER BY date DESC;

-- 2. Lấy TẤT CẢ indicators cho một ngày
SELECT indicator_name, value_numeric
FROM vni.indicator_values
WHERE symbol = 'VCB' AND date = '2025-10-13';

-- 3. Count indicators per symbol
SELECT symbol, COUNT(DISTINCT indicator_name) as indicator_count
FROM vni.indicator_values
WHERE date = CURRENT_DATE
GROUP BY symbol;

-- 4. Storage statistics
SELECT 
    COUNT(*) as total_records,
    COUNT(DISTINCT symbol) as symbols,
    COUNT(DISTINCT indicator_name) as indicators,
    COUNT(DISTINCT date) as dates
FROM vni.indicator_values;
```

---

## 📊 Storage Estimation

### Current Setup (Vertical + Optimized)

**Per Symbol per Day:**
- 35 indicators × ~30 valid values (some NaN) = **~30 rows**
- Each row: ~50 bytes (symbol + date + name + value + timestamp)
- **Total: ~1.5 KB per symbol per day**

**For 100 Symbols × 3 Years:**
- 100 symbols × 750 trading days × 30 rows = **2.25M rows**
- 2.25M × 50 bytes = **~110 MB**
- With indexes: **~200 MB total**

**Old Setup (50 indicators, with NULL):**
- Would be: **~300 MB** ❌

**Savings: 33% reduction** ✅

---

## 🔬 Testing

### Test Suite

```bash
# Run optimized test suite
python test_indicators_optimized.py
```

**Tests include:**
1. ✅ Health Check
2. ✅ Daily Calculation (ALL symbols from stock_config)
3. ✅ Daily Calculation (Single symbol - VCB)
4. ✅ Backdate 90 days (VCB)
5. ✅ 3-Year Backdate Info
6. ✅ Database Optimization Verification

### Manual Testing

```bash
# Test daily all symbols
curl "http://localhost:8000/indicators/calculate-daily"

# Test single symbol
curl "http://localhost:8000/indicators/calculate-daily?symbols=VCB"

# Test backdate
curl "http://localhost:8000/indicators/backdate?symbols=VCB&lookback_days=30"

# Query results
curl "http://localhost:8000/indicators/VCB?limit=5"
```

---

## 🚀 Deployment Guide

### Initial Setup (First Time)

```bash
# 1. Backdate 3 years for ALL active stocks
curl "http://localhost:8000/indicators/backdate"

# This will:
# - Load all symbols from vni.stock_config where is_active=true
# - Calculate 3 years (1095 days) of data
# - Take ~30-60 minutes for 92 symbols
# - Create ~200MB of data
```

### Daily Operation (Cron Job)

```bash
# Add to crontab
crontab -e

# Run daily at 18:00 (after market close)
0 18 * * 1-5 curl "http://your-server:8000/indicators/calculate-daily"
```

### Adding New Stocks

```sql
-- Add to stock_config
INSERT INTO vni.stock_config (symbol, industry, exchange, is_active)
VALUES ('XXX', 'Technology', 'HOSE', true);

-- Daily job will auto-include it
-- Or manually backdate:
-- curl "http://localhost:8000/indicators/backdate?symbols=XXX&lookback_days=365"
```

---

## 🛠️ Architecture Principles

### 1️⃣ Single Responsibility
- `indicator_calculator.py`: Pure calculation logic
- `indicator_service.py`: Orchestration & DB operations
- `indicators.py`: API endpoints

### 2️⃣ Separation of Concerns
- Calculator: Stateless, no DB dependency
- Service: Transaction management
- Router: HTTP handling

### 3️⃣ Config-Driven
- All indicators in `INDICATOR_CONFIG` dict
- Easy to add/remove indicators
- Parameters externalized

### 4️⃣ Stateless & Reproducible
- Same input = same output
- No side effects in calculation
- Idempotent operations (UPSERT)

### 5️⃣ Comprehensive Logging
```python
logger.info(f"📊 {symbol}: Calculating {len(INDICATOR_CONFIG)} indicators")
logger.info(f"✅ {symbol}: {records} records in {duration:.2f}s")
logger.error(f"❌ {symbol}: {error_msg}")
```

### 6️⃣ Optimized Storage
- Vertical format (easy growth)
- Only NOT NULL values
- UPSERT for safety
- Indexed for performance

---

## 📚 Technical Indicators Reference

### Trend Indicators
- **EMA/SMA**: Moving averages for trend identification
- **Golden Cross**: EMA20 > EMA50 (bullish)
- **Death Cross**: EMA20 < EMA50 (bearish)

### Momentum Indicators
- **RSI**: 70+ overbought, 30- oversold
- **MACD**: Signal line crossover
- **Stochastic**: %K/%D crossover

### Volatility Indicators
- **ATR**: Measure of volatility
- **Bollinger Bands**: Price envelope

### Volume Indicators
- **OBV**: Cumulative volume flow
- **VWAP**: Average price weighted by volume
- **MFI**: Money Flow Index

### Advanced Indicators
- **Ichimoku Cloud**: Multi-component trend system
- **SuperTrend**: Trend following indicator
- **ADX**: Trend strength measurement

---

## 🔥 Performance Optimization Tips

### 1. Batch Processing
```bash
# Instead of all symbols at once:
curl "http://localhost:8000/indicators/backdate?symbols=VCB,MBB,CTG,HPG,VNM"
# Run in batches of 10-20 symbols
```

### 2. Off-Peak Hours
```bash
# Run heavy operations at night
0 2 * * * curl "http://localhost:8000/indicators/backdate?lookback_days=90"
```

### 3. Incremental Backdate
```bash
# Year 1
curl "http://localhost:8000/indicators/backdate?from_date=2024-10-01&to_date=2025-10-13"

# Year 2
curl "http://localhost:8000/indicators/backdate?from_date=2023-10-01&to_date=2024-09-30"

# Year 3
curl "http://localhost:8000/indicators/backdate?from_date=2022-10-01&to_date=2023-09-30"
```

### 4. Monitor PostgreSQL
```sql
-- Check table size
SELECT pg_size_pretty(pg_total_relation_size('vni.indicator_values'));

-- Check row count
SELECT COUNT(*) FROM vni.indicator_values;

-- Check by symbol
SELECT symbol, COUNT(*) as records
FROM vni.indicator_values
GROUP BY symbol
ORDER BY records DESC;
```

---

## 🎓 Best Practices

### ✅ DO

1. **Run daily calculations via cron**
2. **Monitor PostgreSQL storage usage**
3. **Test with single symbol first**
4. **Backdate in batches for large datasets**
5. **Use UPSERT for safe re-runs**

### ❌ DON'T

1. **Don't run 3-year backdate during trading hours**
2. **Don't backdate without testing first**
3. **Don't ignore failed symbol calculations**
4. **Don't add indicators without testing**
5. **Don't run concurrent backdate jobs**

---

## 📞 Support & Troubleshooting

### Common Issues

**1. "No price data available"**
```bash
# Check if stock_data exists
SELECT COUNT(*) FROM vni.stock_data WHERE symbol = 'VCB';

# Sync price data first
curl "http://localhost:8000/sync/symbol/VCB"
```

**2. "All indicators are NULL"**
- Not enough historical data (need 200+ days for SMA200)
- Run backdate with longer lookback

**3. "Slow calculation"**
- Too many symbols at once
- Use batch processing
- Check PostgreSQL CPU/RAM

**4. "Storage full"**
```sql
-- Clean old data
DELETE FROM vni.indicator_values WHERE date < CURRENT_DATE - 1095;
```

---

## 📝 Changelog

### v1.0.0 (2025-10-13)
- ✅ Optimized from 50 to 35 indicators (30% reduction)
- ✅ Vertical storage format
- ✅ Only NOT NULL values stored
- ✅ 3-year backdate support
- ✅ Auto-load from stock_config
- ✅ Comprehensive test suite

---

**Made with ❤️ for VN Stock Market**

*CFA Expert | Google Python Expert | Google Architect*
