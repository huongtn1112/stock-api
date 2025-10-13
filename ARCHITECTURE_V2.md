# 📐 System Architecture - VN Stock Sync API v2.0

**Last Updated:** 2025-10-13  
**Version:** 2.0.0  
**Author:** Expert System

---

## 🎯 Design Principles

Following Google's Software Engineering Best Practices:

1. **Single Responsibility** - Each module does ONE thing well
2. **Separation of Concerns** - Logic separate from I/O
3. **Config-Driven** - Behavior controlled by settings
4. **Stateless Functions** - Pure functions where possible
5. **Reproducible** - Same input → same output
6. **Logging** - Comprehensive structured logging
7. **Testable** - Unit testable components
8. **Open-Closed** - Easy to extend, hard to break
9. **Versioned** - Clear version history
10. **Clean Code** - Readable, maintainable, documented

---

## 📦 Module Architecture

```
stock-api/
├── app/
│   ├── main.py                          # FastAPI application entry
│   ├── settings.py                      # Configuration (DATABASE_URL, etc.)
│   ├── db.py                            # Database connection pool
│   ├── models.py                        # SQLAlchemy ORM models
│   ├── crud.py                          # Database CRUD operations
│   │
│   ├── routers/                         # API endpoints (routing layer)
│   │   ├── health.py                    # GET /health
│   │   ├── sync.py                      # Sync endpoints
│   │   └── admin.py                     # Admin operations
│   │
│   └── services/                        # Business logic layer
│       ├── sync_service.py              # Core sync logic
│       ├── sync_helpers.py              # Smart batch sync (v2.0)
│       ├── vnstock_client.py            # vnstock API client
│       ├── trading_calendar.py          # Vietnam trading days
│       ├── data_validator.py            # ✨ NEW: Data quality checks
│       └── rate_limiter.py              # Rate limiting
│
├── SMART_BATCH_TODAY.md                 # Smart sync documentation
├── MIGRATION_V2.md                      # Migration guide
├── TESTING_CHECKLIST.md                 # Test suite
├── API_DOCS.md                          # API documentation
└── requirements.txt                     # Python dependencies
```

---

## 🔄 Data Flow

### 1. Smart Batch-Today Sync (v2.0)

```
┌─────────────────────────────────────────────────────────────────┐
│                    GET /v1/sync/batch-today                     │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         ▼
              ┌──────────────────────┐
              │  Check Current Time  │
              │   & Trading Status   │
              └──────────┬───────────┘
                         │
         ┌───────────────┴────────────────┐
         │                                │
         ▼                                ▼
┌────────────────────┐         ┌─────────────────────┐
│  INTRADAY MODE     │         │    EOD MODE         │
│  (09:00 - 15:00)   │         │   (After 15:00)     │
├────────────────────┤         ├─────────────────────┤
│ • Priority symbols │         │ • All active        │
│ • Real-time prices │         │   symbols           │
│ • 5-min intervals  │         │ • Full day data     │
└────────┬───────────┘         └──────────┬──────────┘
         │                                │
         └────────────────┬───────────────┘
                          │
                          ▼
            ┌─────────────────────────┐
            │  sync_service.sync()    │
            │  • Calculate missing    │
            │  • Fetch from vnstock   │
            │  • Validate data ✨     │
            │  • Bulk upsert          │
            └────────────┬────────────┘
                         │
                         ▼
            ┌─────────────────────────┐
            │   Data Validator ✨     │
            │  • Price sanity         │
            │  • OHLC consistency     │
            │  • Volume checks        │
            │  • Statistical anomalies│
            └────────────┬────────────┘
                         │
                         ▼
            ┌─────────────────────────┐
            │   PostgreSQL Database   │
            │   schema: vni           │
            │   table: stock_data     │
            └─────────────────────────┘
```

---

## 🧩 Component Details

### 1. API Layer (`routers/`)

**Responsibility:** HTTP request handling, input validation, response formatting

**Key Functions:**
- `sync.batch_today()` - Smart batch sync endpoint
- `sync.sync_symbol()` - Single symbol sync
- `sync.batch_daily()` - Daily batch sync
- `health.health_check()` - Health endpoint

**Principles:**
- Thin layer - delegates to services
- No business logic
- HTTP concerns only
- Returns proper status codes

---

### 2. Service Layer (`services/`)

#### A. Sync Service (`sync_service.py`)

**Responsibility:** Core sync orchestration

**Key Functions:**
```python
async def sync_symbol(
    symbol: str,
    from_date: Optional[date] = None,
    to_date: Optional[date] = None,
    session: Optional[AsyncSession] = None
) -> Dict[str, Any]
```

**Logic Flow:**
1. Get existing dates from database
2. Calculate missing TRADING days (via trading_calendar)
3. Fetch data from vnstock
4. **NEW:** Validate data quality
5. Filter to only missing dates
6. Bulk upsert to database

**Optimization:**
- Session isolation (no shared state)
- Smart ignore logic (current month awareness)
- Chunked fetching for large ranges

---

#### B. Sync Helpers (`sync_helpers.py`) ✨ NEW

**Responsibility:** Smart batch sync strategies

**Key Functions:**
```python
async def sync_intraday_realtime_prices(telegram: Optional[TelegramNotifier] = None)
    """INTRADAY: Priority symbols only, real-time updates"""

async def sync_eod_batch_all_symbols(telegram: Optional[TelegramNotifier] = None)
    """EOD: All symbols, full day sync"""

def is_market_hours() -> bool
    """Pure function: Check if current time is market hours"""
```

**Design:**
- Context-aware (time-based mode selection)
- Config-driven (priority symbols from database)
- Stateless functions
- Telegram notification integration

---

#### C. VNStock Client (`vnstock_client.py`)

**Responsibility:** vnstock API interaction

**Features:**
- Retry logic (3 attempts, exponential backoff)
- Rate limiting (respect free tier limits)
- Data normalization
- Error handling

**Key Function:**
```python
async def fetch_ohlcv(
    symbol: str,
    start_date: date,
    end_date: date,
    chunk_days: Optional[int] = None
) -> List[Dict[str, Any]]
```

**Improvements v2.0:**
- Better parsing with `_parse_record()`
- Type safety (Optional handling)
- Clear logging

---

#### D. Data Validator (`data_validator.py`) ✨ NEW

**Responsibility:** Data quality assurance

**Validation Checks:**
1. **Price Sanity** - No negative/zero prices
2. **Volume Validity** - Non-zero on trading days
3. **Duplicate Detection** - No duplicate dates
4. **OHLC Consistency** - high ≥ low (with tolerance)
5. **Price Continuity** - No extreme jumps (>20%)
6. **Statistical Anomalies** - Z-score outlier detection

**Architecture:**
```python
class DataValidator:
    def validate_records(records, symbol) -> List[ValidationIssue]
        """Run all validators, return issues"""
    
    def _check_price_sanity(...)
    def _check_volume_validity(...)
    def _check_duplicates(...)
    def _check_ohlc_consistency(...)  # With rounding tolerance
    def _check_price_continuity(...)
    def _check_statistical_anomalies(...)
```

**Key Features:**
- Single Responsibility (each check = one function)
- Severity levels (INFO, WARNING, ERROR, CRITICAL)
- Tolerance for real-world data (rounding, ATC/ATO)
- Detailed logging

---

#### E. Trading Calendar (`trading_calendar.py`)

**Responsibility:** Vietnam trading day determination

**Data:**
- Vietnam public holidays (2020-2030)
- Special closures (COVID-19, etc.)
- Configurable missing days

**Key Functions:**
```python
def is_trading_day(d: date) -> bool
    """Check if date is trading day"""

def generate_trading_days(from_date, to_date) -> Set[date]
    """Get all trading days in range"""

def get_missing_trading_days(from_date, to_date, existing) -> Set[date]
    """Calculate missing trading days"""
```

**Recent Fix:**
- ✅ Removed Oct 13, 2025 from hardcoded missing days
- Verified vnstock has data for this date

---

#### F. Rate Limiter (`rate_limiter.py`)

**Responsibility:** API rate limiting

**Implementation:**
- Token bucket algorithm
- Per-symbol rate limiting
- Separate limits for intraday vs daily

**Usage:**
```python
await vnstock_rate_limiter.acquire(symbol)
# Now safe to call vnstock API
```

---

## 🗄️ Database Schema

### Table: `vni.stock_data`

```sql
CREATE TABLE vni.stock_data (
    symbol VARCHAR(10) NOT NULL,
    date DATE NOT NULL,
    open NUMERIC(10, 2),
    high NUMERIC(10, 2),
    low NUMERIC(10, 2),
    close NUMERIC(10, 2),
    volume BIGINT,
    PRIMARY KEY (symbol, date)
);

CREATE INDEX idx_stock_data_date ON vni.stock_data (date);
CREATE INDEX idx_stock_data_symbol ON vni.stock_data (symbol);
```

**Design:**
- Composite primary key (symbol, date) prevents duplicates
- Indexes for fast queries
- Numeric types for price precision

### Table: `vni.stock_config`

```sql
CREATE TABLE vni.stock_config (
    symbol VARCHAR(10) PRIMARY KEY,
    industry VARCHAR(100),
    exchange VARCHAR(10),
    is_active BOOLEAN DEFAULT TRUE,
    priority INTEGER DEFAULT 0
);
```

**Design:**
- `is_active` controls which symbols to sync
- `priority` determines intraday sync order

---

## ⚙️ Configuration

### Environment Variables (`.env`)

```bash
# Database
DATABASE_URL=postgres://user:pass@host:port/db?sslmode=require

# Performance
MAX_WORKERS=3                 # Parallel sync workers
CONNECTION_POOL_SIZE=3        # DB connection pool
MAX_OVERFLOW=5                # Extra connections when needed
CHUNK_DAYS=180                # Days per fetch chunk

# Data Settings
DEFAULT_YEARS=5               # Default history to fetch
DATA_READY_HOUR=16            # Hour when EOD data available

# Rate Limiting
MAX_REQUESTS_PER_MINUTE=30    # vnstock API limit
INTRADAY_MAX_REQUESTS=60      # Higher limit for intraday
```

---

## 🔒 Error Handling Strategy

### 1. Retry Logic

**Where:** vnstock_client.py

**Strategy:**
- 3 attempts with exponential backoff (2s, 4s, 10s)
- Retry on: ConnectionError, TimeoutError, ValueError
- Fail fast on: Authentication errors, Invalid symbols

### 2. Validation

**Where:** data_validator.py

**Strategy:**
- Validate BEFORE database insert
- Log all issues (INFO, WARNING, ERROR, CRITICAL)
- Filter out CRITICAL issues
- Continue with warnings (don't block sync)

### 3. Database

**Strategy:**
- Upsert (INSERT ... ON CONFLICT DO UPDATE)
- Transaction rollback on error
- Connection pool prevents exhaustion

### 4. API

**Strategy:**
- Try-except at endpoint level
- Return proper HTTP status codes
- Detailed error messages in response

---

## 📊 Monitoring & Observability

### Logging

**Format:** Structured JSON (for easy parsing)

```json
{
  "time": "2025-10-13 20:00:00",
  "level": "INFO",
  "message": "✅ VNM: Inserted 10 records"
}
```

**Levels:**
- DEBUG: Detailed flow
- INFO: Normal operations
- WARNING: Potential issues (non-blocking)
- ERROR: Failed operations (recoverable)
- CRITICAL: System failures

### Health Checks

**Endpoint:** `GET /health`

**Checks:**
- Database connection
- (Future) External API reachability
- (Future) Disk space, memory

---

## 🚀 Performance Optimization

### 1. Free Tier Constraints

**PostgreSQL:** 1GB RAM, 1 CPU

**Optimizations:**
- MAX_WORKERS=3 (not 10)
- Connection pool: 3 + 5 overflow
- Chunked fetching (180 days)
- Bulk upserts (not individual INSERTs)

### 2. Async Operations

**Pattern:** Async/await throughout

**Benefits:**
- Non-blocking I/O
- Better resource utilization
- Handles concurrent requests

### 3. Caching

**Trading Calendar:**
- Cache loaded once per day
- Avoid repeated DB queries

---

## 🧪 Testing Strategy

### Unit Tests

**Coverage:**
- ✅ Data validator (all checks)
- ✅ Trading calendar (holidays, weekends)
- ⏳ Sync service (mocked vnstock)
- ⏳ Rate limiter

### Integration Tests

**Coverage:**
- ✅ Full sync flow (API → DB)
- ✅ Validation integration
- ⏳ Error scenarios

### Performance Tests

**Metrics:**
- Response time
- Throughput (requests/sec)
- Memory usage
- Database connections

---

## 📝 Future Improvements

### Short Term

1. **Monitoring Dashboard**
   - Grafana + Prometheus
   - Alert on sync failures
   - Track data freshness

2. **More Data Sources**
   - Cross-check with SSI, VNDirect
   - Fallback if vnstock fails

3. **Advanced Validation**
   - Corporate action detection
   - Volume anomaly alerts

### Long Term

1. **Real-time Streaming**
   - WebSocket for live prices
   - Event-driven architecture

2. **Machine Learning**
   - Anomaly detection (LSTM)
   - Price prediction

3. **Scalability**
   - Kubernetes deployment
   - Horizontal scaling
   - Distributed caching (Redis)

---

## 📚 References

- [Google Engineering Practices](https://google.github.io/eng-practices/)
- [12-Factor App](https://12factor.net/)
- [FastAPI Best Practices](https://fastapi.tiangolo.com/tutorial/best-practices/)
- [SQLAlchemy Async](https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html)
- [vnstock Documentation](https://vnstocks.com/)

---

**Last Updated:** 2025-10-13 21:00:00  
**Reviewed By:** Expert System
