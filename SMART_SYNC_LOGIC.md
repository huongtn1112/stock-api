# Smart Sync Logic - Stock Data Missing Detection

## 📊 Overview

Hệ thống tự động phát hiện và đồng bộ dữ liệu cổ phiếu thiếu với logic thông minh dựa trên:
- Độ hoàn thiện của tháng hiện tại
- Giờ giao dịch và thời gian data có sẵn
- Ngày giao dịch vs ngày nghỉ

## 🎯 Logic Rules

### 1. Kiểm tra Độ Hoàn Thiện Tháng Hiện Tại

```python
# Đếm số ngày giao dịch thiếu trong tháng hiện tại
current_month_missing = {d for d in all_missing_dates if d >= current_month_start}

# Nếu hôm nay là ngày giao dịch nhưng data chưa sẵn sàng -> loại hôm nay ra
if is_today_trading_day and current_time < 16:00:
    current_month_missing = {d for d in current_month_missing if d < today}
```

### 2. Quyết Định Chiến Lược Ignore

```python
IF current_month has missing dates:
    → should_ignore_recent = False
    → Sync ALL missing dates (bao gồm cả ngày gần đây)
    
ELSE IF today is trading day AND data not ready (time < 16:00):
    → should_ignore_recent = True
    → Ignore only today
    
ELSE:
    → should_ignore_recent = False
    → DON'T ignore anything
```

### 3. Market Hours Configuration

```python
# settings.py
MARKET_OPEN_HOUR = 9    # 9:00 AM
MARKET_CLOSE_HOUR = 15  # 3:00 PM
DATA_READY_HOUR = 16    # 4:00 PM (data available 1 hour after close)
```

## 📅 Example Scenarios

### Scenario A: Chủ Nhật, Tháng Hiện Tại Thiếu Data
```
Date: 2025-10-12 (Sunday)
Time: 00:30
Missing in Oct: [Oct 6, 7, 8, 9, 10]

Decision:
✅ Current month has 5 missing dates
✅ DON'T ignore anything
✅ Sync ALL missing dates

Result: 5 records inserted
```

### Scenario B: Thứ 6 15:30, Thiếu Hôm Nay
```
Date: 2025-10-11 (Friday)
Time: 15:30
Missing in Oct: [Oct 11]

Decision:
⏰ Today is trading day
⏰ Data not ready (< 16:00)
⏰ Ignore today only

Result: Wait for data, sync other missing dates
```

### Scenario C: Thứ 6 17:00, Thiếu Hôm Nay
```
Date: 2025-10-11 (Friday)
Time: 17:00
Missing in Oct: [Oct 11]

Decision:
✅ Today is trading day
✅ Data ready (>= 16:00)
✅ Current month has missing -> DON'T ignore

Result: Today's data synced ✅
```

### Scenario D: Thứ 2, Tháng Hoàn Chỉnh
```
Date: 2025-10-14 (Monday)
Time: 10:00
Missing in Oct: []

Decision:
✅ Current month complete
✅ No ignore needed
✅ Sync old missing dates only

Result: No October dates to sync
```

## 🔍 Benefits

### 1. Auto-Detection
- Tự động phát hiện tháng chưa hoàn thiện
- Trigger sync khi cần thiết
- Không cần cấu hình thủ công

### 2. Market-Aware
- Tôn trọng giờ giao dịch
- Đợi data sẵn sàng (16:00)
- Phân biệt ngày giao dịch vs ngày nghỉ

### 3. Efficient
- Không call API không cần thiết
- Chỉ sync khi thiếu data
- Tối ưu bandwidth và resources

### 4. Reliable
- Xử lý weekend/holidays
- Xử lý compensatory holidays
- Xử lý special closures (from missing_day table)

## 🛠 Technical Implementation

### Code Location
```
app/services/sync_service.py:
  - sync_symbol() function
  - Lines 60-140: Smart ignore logic
```

### Dependencies
```python
from app.services.trading_calendar import is_trading_day
from app.settings import settings

# Market hours
settings.DATA_READY_HOUR  # 16:00
```

### Key Variables
```python
current_month_missing: Set[date]  # Missing dates in current month
should_ignore_recent: bool         # Whether to ignore recent dates
ignore_cutoff_date: date | None   # Date to ignore from (if any)
```

## 📊 Testing

### Test VCB Sync
```bash
python -c "
import asyncio
from app.services.sync_service import sync_symbol
from datetime import date, timedelta

async def test():
    result = await sync_symbol('VCB', 
                              date.today() - timedelta(days=60),
                              date.today())
    print(f'Status: {result[\"status\"]}')
    print(f'Inserted: {result[\"inserted\"]}')

asyncio.run(test())
"
```

### Check Database
```sql
SELECT date, close, volume
FROM vni.stock_data 
WHERE symbol = 'VCB' 
AND date >= '2025-10-01'
ORDER BY date;
```

## 🔄 Migration Notes

### From Old Logic (BROKEN)
```python
# OLD: Ignored entire previous month + current month (41 days!)
ignore_start = last_month_start  # 2025-09-01
```

### To New Logic (FIXED)
```python
# NEW: Smart ignore based on current month completeness
if has_current_month_missing:
    should_ignore_recent = False  # Don't ignore, sync everything
else:
    should_ignore_recent = True   # Only ignore today if data not ready
```

## 📈 Performance Impact

### Before Fix
- VCB Oct 1-10: ❌ Not synced (ignored)
- Missing count: 0 (incorrect filtering)
- API calls: Minimal but incomplete data

### After Fix
- VCB Oct 1-10: ✅ All synced
- Missing count: 5 → 0 (correct)
- API calls: Efficient, only when needed

## 🎯 Future Enhancements

1. **Configurable Data Ready Time**
   - Allow per-exchange configuration
   - Handle different timezones

2. **Smart Retry**
   - Auto-retry failed syncs
   - Exponential backoff

3. **Monitoring**
   - Track sync success rates
   - Alert on consistent failures

4. **Batch Optimization**
   - Group symbols by missing patterns
   - Parallel sync with smart batching

## 📝 Related Documentation

- [Trading Calendar](app/services/trading_calendar.py) - Holiday management
- [Missing Days API](app/routers/missing_days.py) - Special closures
- [Settings](app/settings.py) - Market hours configuration
