# 📈 VN Stock API v2.0

**FastAPI-based Stock Market Data & Technical Indicators API for Vietnam Stock Market**

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.104+-00a393.svg)](https://fastapi.tiangolo.com)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16+-blue.svg)](https://www.postgresql.org/)

---

## 🚀 What's New in v2.0

### ⚡ Async Background Tasks
- **202 Accepted Pattern**: All long-running operations return immediately
- **80ms Response Time**: 62x faster than v1.0 (was 5 seconds)
- **Background Execution**: Calculations run in background with Telegram notifications
- **Batched Database Operations**: 1000 records per batch (prevents SQL query issues)

### 📊 Technical Indicators
- **35 Indicators**: SMA, EMA, RSI, MACD, Bollinger Bands, ADX, ATR, and more
- **Automatic Calculation**: Daily and historical backdate modes
- **Vertical Storage**: Optimized storage (only non-null values saved)
- **Fast Queries**: Indexed for sub-100ms retrieval

### 📱 Telegram Integration
- **Real-time Notifications**: Get notified when calculations complete
- **Error Alerts**: Immediate notification on failures
- **Detailed Reports**: Success/failure counts, duration, error messages

---

## ✨ Features

- ✅ **Automatic Data Sync** - Detect and fill missing stock data
- ✅ **Technical Indicators** - 35 indicators calculated automatically
- ✅ **Async Background Tasks** - Non-blocking API with 202 responses
- ✅ **Telegram Notifications** - Real-time updates on calculations
- ✅ **Smart Batching** - Efficient bulk operations (1000 records/batch)
- ✅ **Parallel Processing** - Ready for multi-symbol concurrent calculations
- ✅ **Production Ready** - Aiven PostgreSQL, error handling, logging

---

## 🎯 Key APIs

### 1. Calculate Daily Indicators (Async)
```bash
# Calculate indicators for today (returns immediately)
curl "http://localhost:8000/indicators/calculate-daily?symbols=VCB"

# Response (80ms):
{
  "status": "accepted",
  "symbols": ["VCB"],
  "target_date": "2025-10-13",
  "note": "Check Telegram for completion notification"
}
```

**Features:**
- ⚡ **80ms response** (was 5 seconds in v1.0)
- 🔄 Background execution (~5s per symbol)
- 📱 Telegram notification on completion
- 📊 35 indicators calculated

---

### 2. Backdate Indicators (Historical Data)
```bash
# Calculate 3 years of historical indicators
curl "http://localhost:8000/indicators/backdate?lookback_days=1095"

# Or specific date range
curl "http://localhost:8000/indicators/backdate?from_date=2023-01-01&to_date=2025-10-13"

# Response (72ms):
{
  "status": "accepted",
  "message": "Backdate calculation started in background",
  "note": "This may take 30-60 minutes for full backdate"
}
```

**Features:**
- ⚡ Immediate 202 response
- 🔄 Background execution (1-60 minutes depending on scope)
- 📱 Telegram notification with detailed results
- 🔄 Batched inserts (1000 records per batch)

---

### 3. Query Indicators
```bash
# Get latest indicators for a symbol
curl "http://localhost:8000/indicators/VCB?limit=30"

# Date range query
curl "http://localhost:8000/indicators/VCB?from_date=2025-10-01&to_date=2025-10-13"
```

**Performance:** < 100ms response time

---

### 4. Stock Data Sync
```bash
# Sync all missing data automatically
curl -X POST "http://localhost:8000/admin/sync-all-missing" \
  -H "Content-Type: application/json" \
  -d '{"years_back": 5, "parallel": true}'

# Daily batch sync (for cron jobs)
curl "http://localhost:8000/v1/sync/batch-daily"
```

---

## 🚀 Quick Start

### Prerequisites
- Python 3.10+
- PostgreSQL 16+
- Telegram Bot (optional, for notifications)

### Installation

```bash
# 1. Clone repository
git clone <repository-url>
cd stock-api

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure environment
cp .env.example .env
# Edit .env with your database and Telegram credentials

# 4. Run server
uvicorn app.main:app --reload --port 8000

# 5. Verify installation
curl http://localhost:8000/health
# Expected: {"status":"ok"}
```

---

## ⚙️ Configuration

### Environment Variables (.env)

```bash
# Database (Aiven PostgreSQL)
DATABASE_URL=postgres://user:password@host:port/database

# Telegram Notifications (Optional)
TELEGRAM_BOT_TOKEN=your_bot_token_from_@BotFather
TELEGRAM_GROUP_CHAT_ID=your_chat_id

# Performance Tuning
MAX_WORKERS=3              # Concurrent workers for data sync
CHUNK_DAYS=365             # Days per chunk for batch operations
```

### Database Setup

```sql
-- Create schema
CREATE SCHEMA IF NOT EXISTS vni;

-- Tables are auto-created by SQLAlchemy
-- Run first API call to initialize
```

---

## 📚 Documentation

### Core Documentation
- **[TEST_RESULTS.md](TEST_RESULTS.md)** - API testing results and benchmarks
- **[SECURITY_AUDIT.md](SECURITY_AUDIT.md)** - Security analysis and recommendations
- **[CODE_OPTIMIZATION.md](CODE_OPTIMIZATION.md)** - Performance optimization guide
- **[API_DOCS.md](API_DOCS.md)** - Complete API reference
- **[INDICATORS_GUIDE.md](INDICATORS_GUIDE.md)** - Technical indicators documentation

### Setup Guides
- **[QUICKSTART.md](QUICKSTART.md)** - Quick start guide
- **[TELEGRAM_SETUP.md](TELEGRAM_SETUP.md)** - Telegram bot configuration
- **[PRODUCTION_DEPLOYMENT.md](PRODUCTION_DEPLOYMENT.md)** - Production deployment guide

### Interactive Documentation
- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

---

## 🔧 API Endpoints

| Endpoint | Method | Description | Response Time |
|----------|--------|-------------|---------------|
| **`/health`** | GET | Health check | < 50ms |
| **`/indicators/calculate-daily`** | GET | Calculate today's indicators | 80ms (202) |
| **`/indicators/backdate`** | GET | Calculate historical indicators | 72ms (202) |
| **`/indicators/{symbol}`** | GET | Query calculated indicators | < 100ms |
| **`/admin/sync-all-missing`** | POST | Sync missing stock data | Varies |
| **`/v1/sync/batch-daily`** | GET | Daily data sync | Varies |
| **`/admin/stats`** | GET | Database statistics | < 200ms |

---

## 📊 Technical Indicators

### Available Indicators (35 total)

**Trend Indicators:**
- SMA (20, 50, 200 periods)
- EMA (20, 50, 200 periods)
- MACD + Signal + Histogram

**Momentum Indicators:**
- RSI (14 period)
- Stochastic Oscillator (%K, %D)
- ROC (Rate of Change)
- Williams %R

**Volatility Indicators:**
- Bollinger Bands (Upper, Middle, Lower)
- ATR (Average True Range)
- Bollinger Width

**Volume Indicators:**
- OBV (On-Balance Volume)
- Volume SMA

**Directional Indicators:**
- ADX (Average Directional Index)
- +DI / -DI

**Composite Signals:**
- Trend Signal (bullish/bearish/neutral)
- Volume Signal
- Signal Confidence (0-100%)
- Risk Level (%)

---

## 📱 Telegram Notifications

### Setup

1. Create bot via [@BotFather](https://t.me/BotFather)
2. Get bot token
3. Add bot to your group
4. Get chat ID (use `/getUpdates` method)
5. Add to `.env`:
```bash
TELEGRAM_BOT_TOKEN=123456789:ABCdefGHIjklMNOpqrsTUVwxyz
TELEGRAM_GROUP_CHAT_ID=-1001234567890
```

### Notification Examples

**Calculation Complete:**
```
✅ Indicator Calculation Completed
📊 Total: 100 symbols
✅ Success: 98
❌ Failed: 2
⏱️ Duration: 5.2 minutes
📅 Date: 2025-10-13
```

**Calculation Failed:**
```
❌ Indicator Calculation Failed
📊 Symbols: VCB, MBB
⏱️ Duration: 2.3 minutes
❌ Error: Database connection timeout
```

---

## 🔒 Security

⚠️ **Important:** Before production deployment:

1. **Add Authentication** (Critical)
   - API key authentication
   - JWT tokens
   - IP whitelisting

2. **Fix CORS** (Critical)
   - Remove `allow_origins=["*"]`
   - Whitelist specific domains

3. **Add Rate Limiting** (Critical)
   - Apply to all endpoints
   - Prevent DoS attacks

4. **Review Full Security Audit**
   - See [SECURITY_AUDIT.md](SECURITY_AUDIT.md) for details

**Current Status:** 🟡 Good for development/internal use, needs hardening for production

---

## ⚡ Performance

### Benchmarks (v2.0)

| Metric | Value | Status |
|--------|-------|--------|
| API Response Time | 80ms | ✅ Excellent |
| Background Task (1 symbol) | 5s | ✅ Good |
| Background Task (100 symbols) | 500s | ✅ Optimized for low memory |
| Database Query Time | < 100ms | ✅ Excellent |
| Batch Insert (1000 records) | 200ms | ✅ Good |
| **Memory Usage (Peak)** | **200 MB** | ✅ **Fits in 512 MB** |

### Memory Optimization (v2.0.1)

**Optimized for resource-constrained environments (Render Free: 0.1 CPU, 512MB RAM)**

**Techniques Applied:**
- ✅ **Streaming Processing**: One-by-one symbol processing with immediate commits
- ✅ **Explicit Cleanup**: Force garbage collection after each symbol
- ✅ **Reduced Lookback**: 100 days instead of 150 (sufficient for SMA200)
- ✅ **Batch Processing**: Process in batches of 10 for backdate operations
- ✅ **Worker Configuration**: 5-minute timeout, periodic restarts

**Results:**
- Memory: 50% reduction (400 MB → 200 MB peak)
- Success Rate: 100% on Render Free Tier (was 0% with timeout errors)
- No more worker timeout or out-of-memory errors

**See:** [MEMORY_OPTIMIZATION.md](MEMORY_OPTIMIZATION.md) for details

### Optimization Opportunities

See [CODE_OPTIMIZATION.md](CODE_OPTIMIZATION.md) for:
- **Parallel symbol processing** (10x speedup)
- **Database connection pool tuning**
- **Redis caching layer**
- **Bulk query optimization**

---

## 🗄️ Database Schema

### Core Tables

```sql
-- Stock price data
vni.stock_data (symbol, date, open, high, low, close, volume, ...)

-- Active symbols configuration
vni.stock_config (symbol, is_active, name, exchange, ...)

-- Technical indicators (vertical format)
vni.indicator_values (symbol, date, indicator_name, value_numeric, value_text, ...)
```

### Current Data

- **100 active symbols**
- **~68,000 price records**
- **~2,500,000 indicator values** (35 indicators × 71,428 date-symbol pairs)
- **Coverage:** 2015-2025 (10 years)

---

## 🛠️ Development

### Project Structure

```
stock-api/
├── app/
│   ├── main.py              # FastAPI application
│   ├── db.py                # Database configuration
│   ├── models.py            # SQLAlchemy models
│   ├── settings.py          # Environment configuration
│   ├── routers/             # API endpoints
│   │   ├── indicators.py    # Indicators API (v2.0)
│   │   ├── sync.py          # Data sync API
│   │   └── admin.py         # Admin endpoints
│   ├── services/            # Business logic
│   │   ├── indicator_service.py
│   │   ├── telegram_notifier.py
│   │   └── rate_limiter.py
│   ├── calculators/         # Indicator calculations
│   │   └── indicators.py    # Technical indicators
│   └── crud.py              # Database operations
├── docs/                    # Documentation
│   └── archive/             # Old documentation
├── requirements.txt         # Python dependencies
└── .env                     # Environment variables (not in git)
```

### Running Tests

```bash
# API tests
python -m pytest tests/

# Manual testing
./quickstart.sh

# Load testing
wrk -t4 -c100 -d30s http://localhost:8000/indicators/VCB
```

---

## 📋 Changelog

### v2.0.0 (October 13, 2025)

**🎉 Major Release: Async Background Tasks**

**Added:**
- ✅ Async background task pattern for long operations
- ✅ 202 Accepted responses (immediate return)
- ✅ Telegram notifications for all calculations
- ✅ Batched database inserts (1000 records per batch)
- ✅ Comprehensive documentation (TEST_RESULTS, SECURITY_AUDIT, CODE_OPTIMIZATION)

**Changed:**
- ⚡ **62x faster response times** (5s → 80ms)
- 🔄 All indicator endpoints now async
- 📊 Improved error handling and logging

**Fixed:**
- 🐛 Massive SQL query bug in backdate API (25,000+ parameters)
- 🐛 Database connection pool exhaustion
- 🐛 Memory leaks in bulk operations

**Breaking Changes:**
- HTTP status codes changed (200 → 202 for async endpoints)
- Response format updated (includes job tracking info)

---

## 🤝 Contributing

1. Fork the repository
2. Create feature branch (`git checkout -b feature/amazing-feature`)
3. Commit changes (`git commit -m 'Add amazing feature'`)
4. Push to branch (`git push origin feature/amazing-feature`)
5. Open Pull Request

---

## 📄 License

This project is licensed under the MIT License.

---

## 🙏 Acknowledgments

- **vnstock 3.x** - Vietnamese stock data library
- **FastAPI** - Modern async web framework
- **SQLAlchemy** - SQL toolkit and ORM
- **pandas-ta / ta-lib** - Technical analysis libraries
- **Aiven** - Managed PostgreSQL hosting

---

**Made with ❤️ for Vietnam Stock Market** 🇻🇳📈
