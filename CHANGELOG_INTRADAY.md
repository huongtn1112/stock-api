# Changelog - Intraday Data & Rate Limiting Features

## Version 1.1.0 - 2024-01-15

### 🆕 New Features

#### 1. Rate Limiting System
- **File**: `app/services/rate_limiter.py`
- **Purpose**: Prevent "Rate limit exceeded" errors from VCI API
- **Algorithm**: Token bucket with configurable request limits and intervals
- **Implementation**:
  - `vnstock_rate_limiter`: 10 requests/60s, 3s minimum interval (for daily OHLCV)
  - `intraday_rate_limiter`: 5 requests/60s, 5s minimum interval (for intraday data)
  - Async implementation with `asyncio.sleep()` for non-blocking delays
  - Automatic cleanup of old request timestamps

#### 2. Intraday Tick Data Support
- **Tables**: 
  - `vni.stock_data_detail`: Store tick-by-tick trade data
  - `vni.stock_data_detail_config`: Configure which symbols to track
- **Features**:
  - Fetch tick-by-tick data for specific symbols and dates
  - Store: trade_time, price, volume, side (BUY/SELL), match_type, change_percent
  - Query by symbol and time range
  - Automatic duplicate prevention with UNIQUE(symbol, trade_time)
- **Endpoints**:
  - `POST /intraday/sync/{symbol}`: Fetch and store intraday data
  - `GET /intraday/{symbol}`: Query stored tick data with time filters

#### 3. Realtime Price Tracking
- **Table**: `vni.stock_realtime_price`
- **Features**:
  - Current price, bid/ask prices, volume, change percent
  - OHLC for current session
  - Reference/ceiling/floor prices
  - Auto-update on each sync
- **Endpoints**:
  - `POST /intraday/realtime/sync`: Batch sync multiple symbols
  - `POST /intraday/realtime/sync/{symbol}`: Sync single symbol
  - `GET /intraday/realtime/{symbol}`: Get stored realtime price

#### 4. Sync Audit Log
- **Table**: `vni.sync_log`
- **Purpose**: Track all sync operations for debugging and monitoring
- **Logged Info**: sync_type, symbol, date, status, records_count, errors, timing
- **Use Cases**:
  - Monitor sync success rates
  - Debug failed syncs
  - Track data coverage

### 📝 Modified Files

#### app/services/vnstock_client.py
- Added rate limiting to `fetch_ohlcv()` function
- Import and use `vnstock_rate_limiter`
- Prevents API throttling on daily data syncs

#### app/models.py
- Added 4 new ORM models:
  - `StockDataDetailConfig`: Symbol configuration
  - `StockDataDetail`: Intraday tick data
  - `StockRealtimePrice`: Current prices
  - `SyncLog`: Sync history
- All use schema `vni`
- Proper indexes for query performance

#### app/crud.py
- Added 7 new CRUD functions:
  - `get_intraday_symbols()`: Get symbols configured for intraday
  - `get_realtime_symbols()`: Get symbols configured for realtime
  - `bulk_insert_intraday_data()`: Batch insert tick data
  - `upsert_realtime_price()`: Update realtime prices
  - `create_sync_log()`: Log sync operations
  - `get_intraday_data()`: Query tick data
  - `get_realtime_price()`: Get current price

#### app/main.py
- Import and register `intraday` router
- New endpoints available at `/intraday/*`

### 📄 New Files

1. **migrations/002_add_intraday_tables.sql**
   - Database migration for 4 new tables
   - Proper indexes and foreign keys
   - Safe with IF NOT EXISTS checks

2. **app/services/rate_limiter.py**
   - RateLimiter class implementation
   - Token bucket algorithm
   - Thread-safe with asyncio

3. **app/services/vnstock_intraday_client.py**
   - `fetch_intraday()`: Get tick data for a date
   - `fetch_realtime_price()`: Get current price
   - Both with rate limiting and retry logic
   - Handles vnstock3 API properly

4. **app/routers/intraday.py**
   - 5 new API endpoints for intraday features
   - Pydantic models for request/response
   - Proper error handling and validation

5. **INTRADAY_SETUP.md**
   - Complete setup guide
   - Migration instructions
   - API usage examples
   - Troubleshooting tips

### 🔧 Configuration Changes

No changes to existing configuration files. All settings use defaults:
- Rate limits configured in rate_limiter.py
- Connection pool unchanged (3+5 optimized for free tier)
- Max workers unchanged (3 for 1 CPU)

### 🐛 Bug Fixes

**Issue**: "Rate limit exceeded. Bạn đã gửi quá nhiều request tới VCI"
**Solution**: 
- Implemented token bucket rate limiter
- 3-5 second delays between requests
- Automatic retry with exponential backoff
- Separate rate limits for daily vs intraday data

### 📊 Database Schema Changes

```sql
-- New tables (all in schema vni)
vni.stock_data_detail_config   -- Symbol config
vni.stock_data_detail           -- Tick data
vni.stock_realtime_price        -- Current prices
vni.sync_log                    -- Audit log

-- Indexes created
idx_stock_data_detail_symbol
idx_stock_data_detail_time
idx_stock_data_detail_symbol_time
idx_realtime_updated
idx_sync_log_type_date
idx_sync_log_symbol_date
```

### 🚀 API Endpoints Added

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/intraday/sync/{symbol}` | POST | Sync tick data for symbol |
| `/intraday/{symbol}` | GET | Query tick data |
| `/intraday/realtime/{symbol}` | GET | Get realtime price |
| `/intraday/realtime/sync` | POST | Batch sync realtime |
| `/intraday/realtime/sync/{symbol}` | POST | Sync single realtime |

### 📋 Migration Steps

1. **Run migration SQL**:
   ```bash
   psql "postgres://app:***@..." -f migrations/002_add_intraday_tables.sql
   ```

2. **Add symbol configs**:
   ```sql
   INSERT INTO vni.stock_data_detail_config (symbol, is_active, enable_intraday, enable_realtime, priority)
   VALUES ('VCB', true, true, true, 100);
   ```

3. **Test endpoints**:
   ```bash
   curl -X POST "http://localhost:8000/intraday/sync/VCB"
   curl "http://localhost:8000/intraday/VCB"
   ```

### ⚠️ Breaking Changes

**NONE** - All existing endpoints and functionality remain unchanged.

### 🔮 Future Improvements

1. **Background Scheduler**: Auto-sync intraday data during trading hours
2. **WebSocket Streaming**: Real-time price updates via WebSocket
3. **Data Retention**: Auto-delete old tick data to save space
4. **Aggregation**: Pre-calculate 1-min, 5-min candles from tick data
5. **Dashboard**: Web UI for monitoring sync status and data coverage

### 📚 Documentation Updates

- Created `INTRADAY_SETUP.md` with complete setup guide
- Added API examples for all new endpoints
- Documented rate limiting behavior
- Added troubleshooting section

### 🧪 Testing Recommendations

1. Test rate limiting with multiple concurrent requests
2. Verify tick data accuracy against vnstock website
3. Test with non-trading days (should return proper error)
4. Monitor sync_log table for error patterns
5. Load test with 100+ symbols to verify performance

### 📞 Support

For issues with:
- **Rate limiting**: Check rate_limiter.py configuration
- **Missing data**: Verify symbol config in stock_data_detail_config
- **Slow queries**: Check database indexes are created
- **Memory issues**: Reduce max_workers or pool_size

---

**Total Lines of Code Added**: ~1,200 lines
**Total Files Modified**: 4 files
**Total New Files**: 6 files
**Estimated Development Time**: 2-3 hours
**Database Migration Time**: < 1 minute
