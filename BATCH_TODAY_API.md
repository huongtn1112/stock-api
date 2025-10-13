# API /v1/sync/batch-today

## 📌 Tổng quan
API đồng bộ dữ liệu chứng khoán **CHỈ RIÊNG NGÀY HÔM NAY**, nhanh hơn nhiều so với `/batch-daily` (90 ngày).

## 🎯 Use Case
- Cập nhật EOD (End of Day) data hàng ngày
- Sync nhanh sau giờ đóng cửa thị trường (15:30)
- Không cần sync lại 90 ngày như `/batch-daily`

## 🔗 Endpoint
```
GET /v1/sync/batch-today
```

## 📥 Request
**Không cần parameters** - tự động lấy ngày hôm nay

```bash
curl http://localhost:8000/v1/sync/batch-today
```

## 📤 Response

### Success Response (200)
```json
{
  "status": "accepted",
  "message": "Today's batch sync started in background",
  "date": "2025-10-13",
  "scope": "TODAY ONLY",
  "timestamp": "2025-10-13T10:30:45.123456",
  "note": "Check Telegram for completion notifications"
}
```

### Error Response (500)
```json
{
  "status": "error",
  "message": "Failed to start background task",
  "error": "..."
}
```

## ⚙️ Hoạt động

### 1. Background Task Pattern
- API trả về ngay 200 (accepted)
- Sync chạy background không block request
- Notification qua Telegram khi hoàn thành

### 2. Sync Process
```
1. Load danh sách symbols từ stock_config
2. Chia symbols thành batches (3 workers song song)
3. Với mỗi symbol:
   - Gọi vnstock API lấy data ngày hôm nay
   - UPSERT vào vni.stock_data
   - Log progress
4. Gửi Telegram notification khi xong
```

### 3. Data Fetched
- **Chỉ 1 ngày**: date.today()
- **Tất cả symbols** trong stock_config
- **Columns**: open, high, low, close, volume, value

## 📊 So sánh với /batch-daily

| Feature | /batch-today | /batch-daily |
|---------|--------------|--------------|
| **Ngày sync** | Chỉ hôm nay (1 ngày) | 90 ngày gần nhất |
| **Tốc độ** | ~30-60 giây | ~3-5 phút |
| **API calls** | ~70 calls (70 symbols × 1 day) | ~6,300 calls (70 × 90) |
| **Use case** | EOD update hàng ngày | Initial load, backfill gaps |
| **Overwrite** | UPSERT today only | UPSERT all 90 days |

## 🕐 Cron Job Setup

### Option 1: Chạy 1 lần/ngày (15:45 VN time)
```bash
# /etc/cron.d/stock-sync-daily
45 15 * * 1-5 curl -s http://localhost:8000/v1/sync/batch-today >> /var/log/stock-sync.log 2>&1
```
**Giải thích:**
- `45 15`: 15:45 (sau khi thị trường đóng cửa 15 phút)
- `1-5`: Thứ 2 - Thứ 6 (trading days)
- Redirect log để debug

### Option 2: Script wrapper với retry
```bash
#!/bin/bash
# /home/huongtn/scripts/daily-sync.sh

MAX_RETRIES=3
RETRY_COUNT=0

while [ $RETRY_COUNT -lt $MAX_RETRIES ]; do
    RESPONSE=$(curl -s -w "\n%{http_code}" http://localhost:8000/v1/sync/batch-today)
    HTTP_CODE=$(echo "$RESPONSE" | tail -n1)
    BODY=$(echo "$RESPONSE" | head -n-1)
    
    if [ "$HTTP_CODE" = "200" ]; then
        echo "[$(date)] ✅ Sync started: $BODY"
        exit 0
    else
        RETRY_COUNT=$((RETRY_COUNT + 1))
        echo "[$(date)] ❌ Retry $RETRY_COUNT/$MAX_RETRIES - HTTP $HTTP_CODE"
        sleep 30
    fi
done

echo "[$(date)] 🚨 Failed after $MAX_RETRIES retries"
exit 1
```

**Cron:**
```bash
45 15 * * 1-5 /home/huongtn/scripts/daily-sync.sh >> /var/log/stock-sync-wrapper.log 2>&1
```

### Option 3: Systemd Timer (modern Linux)
```ini
# /etc/systemd/system/stock-sync-daily.service
[Unit]
Description=Daily Stock Data Sync

[Service]
Type=oneshot
ExecStart=/usr/bin/curl -s http://localhost:8000/v1/sync/batch-today
StandardOutput=journal
StandardError=journal

# /etc/systemd/system/stock-sync-daily.timer
[Unit]
Description=Daily Stock Sync Timer

[Timer]
OnCalendar=Mon-Fri 15:45:00 Asia/Ho_Chi_Minh
Persistent=true

[Install]
WantedBy=timers.target
```

**Enable:**
```bash
sudo systemctl enable stock-sync-daily.timer
sudo systemctl start stock-sync-daily.timer
```

## 🧪 Testing

### Test thủ công
```bash
# 1. Call API
curl http://localhost:8000/v1/sync/batch-today

# 2. Check response
# Should return: {"status": "accepted", ...}

# 3. Wait 30-60 seconds

# 4. Check database
psql "postgres://..." -c "
  SELECT symbol, date, close, volume 
  FROM vni.stock_data 
  WHERE date = CURRENT_DATE 
  ORDER BY symbol 
  LIMIT 10;
"

# 5. Check Telegram for notification
```

### Test với ngày cụ thể (for debugging)
```bash
# Sửa tạm trong code:
# target_date = date.today()  →  target_date = date(2025, 10, 10)

curl http://localhost:8000/v1/sync/batch-today
```

## ⚠️ Lưu ý

### 1. Trading Days Only
- Thứ 7, Chủ Nhật → Không có data
- Ngày lễ → Không có data
- vnstock API sẽ trả về empty nếu không phải trading day

### 2. Timing
- **Best time**: 15:45 (sau khi thị trường đóng cửa 15:30)
- **Avoid**: < 15:30 (data chưa đầy đủ)
- **Avoid**: > 18:00 (vnstock API có thể chậm)

### 3. Error Handling
- API timeout: vnstock đôi khi chậm → retry trong script
- Partial failures: Một số symbols fail → vẫn tiếp tục với symbols khác
- Database connection: Check health endpoint trước khi call

### 4. Monitoring
- **Telegram notifications**: Check message sau ~1 phút
- **Database**: Query vni.stock_data để verify
- **Logs**: Check server logs nếu không nhận được notification

## 🔄 Workflow Khuyến nghị

### Daily Routine
```
15:30 - Thị trường đóng cửa
15:45 - Cron job call /batch-today
15:46 - Background sync bắt đầu (3 workers song song)
15:47 - Telegram notification: "✅ Synced 70 symbols for 2025-10-13"
16:00 - (Optional) Call /calculate-daily để tính indicators
```

### Weekly Routine
```
Sunday 02:00 - Call /batch-daily để backfill gaps (nếu có)
```

### Monthly Routine
```
First Sunday - Run backdate script để verify 3 tháng gần nhất
```

## 📝 Example Integration

### Python Script
```python
import requests
from datetime import datetime

def trigger_daily_sync():
    try:
        response = requests.get("http://localhost:8000/v1/sync/batch-today", timeout=10)
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Sync started for {data['date']}")
            return True
        else:
            print(f"❌ Failed: HTTP {response.status_code}")
            return False
    except Exception as e:
        print(f"🚨 Error: {e}")
        return False

if __name__ == "__main__":
    trigger_daily_sync()
```

### Shell Script with Health Check
```bash
#!/bin/bash

# Health check first
if ! curl -sf http://localhost:8000/health > /dev/null; then
    echo "🚨 Server is down"
    exit 1
fi

# Trigger sync
RESPONSE=$(curl -s http://localhost:8000/v1/sync/batch-today)
STATUS=$(echo "$RESPONSE" | jq -r '.status')

if [ "$STATUS" = "accepted" ]; then
    echo "✅ Sync started"
    exit 0
else
    echo "❌ Sync failed: $RESPONSE"
    exit 1
fi
```

## 🎯 Success Metrics

Sau khi chạy batch-today thành công:

```sql
-- Check số lượng symbols được sync
SELECT COUNT(DISTINCT symbol) as synced_symbols
FROM vni.stock_data
WHERE date = CURRENT_DATE;
-- Expected: ~70 (số symbols trong stock_config)

-- Check data integrity
SELECT symbol, close, volume
FROM vni.stock_data
WHERE date = CURRENT_DATE
  AND (close IS NULL OR volume IS NULL);
-- Expected: 0 rows (không có NULL)

-- Check latest sync time
SELECT MAX(date) as latest_date,
       COUNT(DISTINCT symbol) as total_symbols
FROM vni.stock_data;
-- Expected: latest_date = CURRENT_DATE
```

## 🔧 Troubleshooting

### Problem: Response 404 Not Found
**Cause**: Server chưa restart sau khi thêm code mới  
**Solution**: `sudo systemctl restart stock-api`

### Problem: Response 500 Internal Server Error
**Cause**: Database connection issue hoặc vnstock API down  
**Solution**: Check `/health` endpoint, check logs

### Problem: Sync started but no data in DB
**Cause**: Hôm nay không phải trading day (Saturday/Sunday/Holiday)  
**Solution**: Wait until next trading day

### Problem: Partial data (chỉ 30/70 symbols)
**Cause**: vnstock API rate limit hoặc timeout  
**Solution**: Run lại `/batch-today` - UPSERT sẽ không duplicate

### Problem: Không nhận Telegram notification
**Cause**: Telegram bot config sai hoặc network issue  
**Solution**: Check `TELEGRAM_BOT_TOKEN` và `TELEGRAM_CHAT_ID` trong .env

---

## 📚 Related APIs

- **GET /v1/sync/batch-daily**: Sync 90 ngày gần nhất
- **POST /v1/indicators/calculate-daily**: Tính indicators cho ngày hôm nay
- **POST /v1/indicators/backdate**: Tính lại indicators cho khoảng thời gian
- **GET /health**: Health check endpoint

---

**Created**: 2025-10-13  
**Author**: Technical Indicators System  
**Version**: 1.0  
