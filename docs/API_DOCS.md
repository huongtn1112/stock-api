# 📘 API Documentation - VN Stock Sync API

## 🎯 Mục đích

API này giúp đồng bộ dữ liệu chứng khoán Việt Nam từ vnstock vào PostgreSQL, tự động phát hiện và điền dữ liệu còn thiếu.

---

## 🔥 API CHÍNH - ĐỒNG BỘ TẤT CẢ DỮ LIỆU THIẾU

### `POST /admin/sync-all-missing`

**🎯 Đây là API quan trọng nhất** - Tự động đồng bộ TẤT CẢ dữ liệu còn thiếu cho TẤT CẢ mã trong `vni.stock_config` có `is_active=true`.

#### Request

```bash
curl -X POST http://localhost:8000/admin/sync-all-missing \
  -H "Content-Type: application/json" \
  -d '{
    "years_back": 5,
    "parallel": true,
    "max_workers": 8
  }'
```

**Parameters:**
- `years_back` (optional): Số năm lấy dữ liệu (mặc định: 5)
- `parallel` (optional): Chạy song song (mặc định: true)
- `max_workers` (optional): Số workers tối đa (mặc định: 8)

#### Response

```json
{
  "status": "completed",
  "summary": {
    "total_symbols": 100,
    "success": 95,
    "errors": 2,
    "up_to_date": 3,
    "total_records_inserted": 45230,
    "date_range": {
      "from": "2020-10-11",
      "to": "2025-10-11",
      "years": 5
    }
  },
  "details": [
    {
      "symbol": "FPT",
      "status": "success",
      "missing_count": 245,
      "inserted": 245
    },
    {
      "symbol": "VNM",
      "status": "up_to_date",
      "missing_count": 0,
      "inserted": 0
    },
    ...
  ]
}
```

**Use Cases:**
- ✅ Chạy hàng ngày để cập nhật dữ liệu mới nhất
- ✅ Khôi phục dữ liệu sau khi thêm mã mới vào config
- ✅ Điền dữ liệu thiếu sau sự cố

---

## 📊 Thống Kê Database

### `GET /admin/stats`

Xem thống kê tổng quan về database.

#### Request

```bash
curl -X GET http://localhost:8000/admin/stats
```

#### Response

```json
{
  "config": {
    "total_symbols": 100,
    "active_symbols": 100
  },
  "stock_data": {
    "total_records": 250000
  },
  "top_symbols_by_coverage": [
    {
      "symbol": "VCB",
      "records": 2500,
      "earliest": "2020-10-11",
      "latest": "2025-10-11"
    },
    ...
  ]
}
```

---

## 🔄 Đồng Bộ Cơ Bản

### `POST /sync/symbol/{symbol}`

Đồng bộ dữ liệu cho 1 mã cụ thể.

#### Request

```bash
curl -X POST http://localhost:8000/sync/symbol/FPT \
  -H "Content-Type: application/json" \
  -d '{
    "from_date": "2024-01-01",
    "to_date": "2024-12-31"
  }'
```

**Parameters:**
- `symbol` (path): Mã cổ phiếu (VD: FPT, VNM, VCB)
- `from_date` (optional): Ngày bắt đầu (YYYY-MM-DD)
- `to_date` (optional): Ngày kết thúc (YYYY-MM-DD)

#### Response

```json
{
  "symbol": "FPT",
  "status": "success",
  "missing_count": 245,
  "inserted": 245,
  "updated": 0
}
```

**Status values:**
- `success`: Đồng bộ thành công
- `up_to_date`: Không có dữ liệu thiếu
- `no_data`: Không lấy được dữ liệu từ vnstock
- `error`: Có lỗi xảy ra

---

### `POST /sync/all`

Đồng bộ tất cả mã active (low-level API, nên dùng `/admin/sync-all-missing`).

#### Request

```bash
curl -X POST http://localhost:8000/sync/all \
  -H "Content-Type: application/json" \
  -d '{
    "from_date": "2024-01-01",
    "to_date": "2024-12-31",
    "parallel": true
  }'
```

---

## 🔍 Kiểm Tra Dữ Liệu

### `GET /sync/missing/{symbol}`

Kiểm tra số lượng ngày thiếu **KHÔNG FETCH** dữ liệu.

#### Request

```bash
curl -X GET "http://localhost:8000/sync/missing/FPT?from_date=2024-01-01&to_date=2024-12-31"
```

#### Response

```json
{
  "symbol": "FPT",
  "from_date": "2024-01-01",
  "to_date": "2024-12-31",
  "total_trading_days": 247,
  "existing_count": 200,
  "missing_count": 47,
  "missing_dates": [
    "2024-01-15",
    "2024-01-16",
    "2024-02-20",
    ...
  ]
}
```

**Note:** `missing_dates` chỉ trả về tối đa 100 ngày đầu tiên.

---

## 🛠️ Backfill Dữ Liệu

### `POST /admin/backfill`

Backfill dữ liệu lịch sử cho các mã cụ thể hoặc tất cả mã.

#### Request - Backfill tất cả

```bash
curl -X POST http://localhost:8000/admin/backfill \
  -H "Content-Type: application/json" \
  -d '{
    "from_date": "2020-01-01",
    "to_date": "2025-10-11",
    "parallel": true
  }'
```

#### Request - Backfill mã cụ thể

```bash
curl -X POST http://localhost:8000/admin/backfill \
  -H "Content-Type: application/json" \
  -d '{
    "from_date": "2020-01-01",
    "to_date": "2025-10-11",
    "symbols": ["FPT", "VNM", "VCB"],
    "parallel": true
  }'
```

---

## ❤️ Health Check

### `GET /health`

Kiểm tra API có hoạt động không.

```bash
curl -X GET http://localhost:8000/health
```

Response:
```json
{
  "status": "ok"
}
```

---

## 🎯 Workflow Khuyến Nghị

### 1. Initial Setup (Lần đầu)

```bash
# Bước 1: Kiểm tra stats
curl http://localhost:8000/admin/stats

# Bước 2: Backfill toàn bộ dữ liệu 5 năm
curl -X POST http://localhost:8000/admin/sync-all-missing \
  -H "Content-Type: application/json" \
  -d '{"years_back": 5, "parallel": true}'
```

### 2. Cập Nhật Hàng Ngày

```bash
# Chỉ sync dữ liệu thiếu (rất nhanh nếu đã up-to-date)
curl -X POST http://localhost:8000/admin/sync-all-missing \
  -H "Content-Type: application/json" \
  -d '{"years_back": 1, "parallel": true}'
```

### 3. Thêm Mã Mới

```sql
-- Thêm vào database
INSERT INTO vni.stock_config (symbol, industry, exchange, is_active)
VALUES ('ACB', 'Banking', 'HOSE', true);
```

```bash
# Sync ngay mã mới
curl -X POST http://localhost:8000/sync/symbol/ACB \
  -H "Content-Type: application/json" \
  -d '{}'
```

### 4. Troubleshooting

```bash
# Kiểm tra mã nào còn thiếu dữ liệu
curl "http://localhost:8000/sync/missing/FPT?from_date=2024-01-01&to_date=2024-12-31"

# Kiểm tra stats để xác định phạm vi dữ liệu
curl http://localhost:8000/admin/stats
```

---

## 📅 Cron Job Setup

### Render Cron (Tự động)

File `render.yaml` đã cấu hình cron chạy mỗi ngày lúc 22:00 UTC (05:00 sáng VN).

### Manual Cron (Linux)

```bash
# Thêm vào crontab
0 22 * * * curl -X POST http://your-api-url/admin/sync-all-missing -H "Content-Type: application/json" -d '{"parallel":true}'
```

---

## 🔐 Best Practices

### 1. Parallel vs Sequential

**Parallel (Nhanh):**
- ✅ Dùng khi có nhiều mã cần sync
- ✅ Server có tài nguyên tốt
- ⚠️ Có thể bị rate limit từ vnstock

**Sequential (Ổn định):**
- ✅ Kết nối yếu hoặc bị giới hạn băng thông
- ✅ Ít mã cần sync
- ⚠️ Chậm hơn nhiều

### 2. Tối Ưu Performance

```json
{
  "years_back": 1,        // Chỉ sync 1 năm nếu cập nhật thường xuyên
  "parallel": true,       // Luôn dùng parallel nếu có thể
  "max_workers": 16       // Tăng workers nếu server mạnh
}
```

### 3. Xử Lý Lỗi

API tự động:
- ✅ Retry với exponential backoff
- ✅ Skip mã lỗi, tiếp tục với mã khác
- ✅ Báo cáo chi tiết trong response

---

## 📝 Response Status Codes

| Code | Meaning |
|------|---------|
| 200  | Success |
| 400  | Bad Request (invalid date format, etc) |
| 500  | Internal Server Error |

---

## 🚀 Advanced Features

### Environment Variables

```env
DATABASE_URL=postgres://...
DEFAULT_YEARS=5      # Số năm mặc định
MAX_WORKERS=8        # Số workers song song
CHUNK_DAYS=365       # Chunk size khi fetch
```

### Chunking Strategy

API tự động chia nhỏ khoảng thời gian dài:
- Khoảng 5 năm → 5 chunks × 365 ngày
- Giúp tránh timeout
- Dễ xử lý lỗi từng chunk

### Upsert Logic

```sql
INSERT INTO vni.stock_data (symbol, date, open, high, low, close, volume)
VALUES (...)
ON CONFLICT (symbol, date) DO UPDATE SET
  open = EXCLUDED.open,
  high = EXCLUDED.high,
  ...
```

- Tự động update nếu đã tồn tại
- Insert nếu chưa có
- Không tạo duplicate

---

## 🎓 Examples

### Python Script

```python
import requests

BASE_URL = "http://localhost:8000"

# Sync all missing data
response = requests.post(
    f"{BASE_URL}/admin/sync-all-missing",
    json={"years_back": 5, "parallel": True}
)
result = response.json()

print(f"✅ Synced {result['summary']['total_symbols']} symbols")
print(f"✅ Inserted {result['summary']['total_records_inserted']} records")
```

### Shell Script

```bash
#!/bin/bash
# daily_sync.sh - Run this daily

echo "Starting daily sync..."
curl -X POST http://localhost:8000/admin/sync-all-missing \
  -H "Content-Type: application/json" \
  -d '{"years_back": 1, "parallel": true}' \
  | jq '.summary'

echo "Sync completed!"
```

---

## 📞 Liên Hệ & Hỗ Trợ

- 📧 Issues: GitHub Issues
- 📖 Docs: [GUIDE.md](GUIDE.md)
- 🔍 Logs: Check uvicorn logs hoặc Render dashboard

---

**Happy Syncing! 🎉**
