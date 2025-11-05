# Hướng dẫn Sử dụng VN Stock Sync API

## 🚀 Bắt đầu nhanh

### 1. Cài đặt và Chạy Server

```bash
# Chạy server (cách 1 - dùng script)
./run_server.sh

# Hoặc chạy trực tiếp (cách 2)
/home/huongtn/git/stock-api/.venv/bin/python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Server sẽ chạy tại: `http://localhost:8000`

### 2. Kiểm tra API

```bash
# Chạy test tự động
./test_api.sh

# Hoặc test thủ công
curl http://localhost:8000/health
```

## 📋 API Endpoints Chi Tiết

### 1. Health Check
**Mục đích:** Kiểm tra server có hoạt động không

```bash
curl -X GET http://localhost:8000/health
```

**Response:**
```json
{
  "status": "ok"
}
```

---

### 2. Đồng bộ 1 mã cổ phiếu
**Mục đích:** Đồng bộ dữ liệu cho 1 mã cụ thể

```bash
curl -X POST http://localhost:8000/sync/symbol/FPT \
  -H "Content-Type: application/json" \
  -d '{
    "from_date": "2024-01-01",
    "to_date": "2024-12-31"
  }'
```

**Parameters:**
- `symbol` (path): Mã cổ phiếu (VD: FPT, VNM, HPG)
- `from_date` (optional): Ngày bắt đầu (YYYY-MM-DD). Mặc định: 5 năm trước
- `to_date` (optional): Ngày kết thúc (YYYY-MM-DD). Mặc định: hôm nay

**Response:**
```json
{
  "symbol": "FPT",
  "status": "success",
  "missing_count": 245,
  "inserted": 245,
  "updated": 0
}
```

**Các status có thể:**
- `success`: Đồng bộ thành công
- `up_to_date`: Không có dữ liệu thiếu
- `no_data`: Không lấy được dữ liệu từ vnstock
- `error`: Có lỗi xảy ra

---

### 3. Đồng bộ tất cả mã active
**Mục đích:** Đồng bộ tất cả mã có `is_active = true` trong `vni.stock_config`

```bash
# Đồng bộ tuần tự (chậm nhưng ổn định)
curl -X POST http://localhost:8000/sync/all \
  -H "Content-Type: application/json" \
  -d '{
    "from_date": "2024-01-01",
    "to_date": "2024-12-31",
    "parallel": false
  }'

# Đồng bộ song song (nhanh nhưng tốn tài nguyên)
curl -X POST http://localhost:8000/sync/all \
  -H "Content-Type: application/json" \
  -d '{
    "parallel": true
  }'
```

**Parameters:**
- `from_date` (optional): Ngày bắt đầu
- `to_date` (optional): Ngày kết thúc
- `parallel` (optional): `true` = chạy song song, `false` = chạy tuần tự. Mặc định: `false`

**Response:**
```json
{
  "total": 3,
  "results": [
    {
      "symbol": "FPT",
      "status": "success",
      "missing_count": 245,
      "inserted": 245,
      "updated": 0
    },
    {
      "symbol": "VNM",
      "status": "up_to_date",
      "missing_count": 0,
      "inserted": 0,
      "updated": 0
    },
    {
      "symbol": "HPG",
      "status": "success",
      "missing_count": 180,
      "inserted": 180,
      "updated": 0
    }
  ]
}
```

---

### 4. Kiểm tra ngày thiếu (không fetch)
**Mục đích:** Chỉ kiểm tra có bao nhiêu ngày thiếu, KHÔNG fetch dữ liệu

```bash
curl -X GET "http://localhost:8000/sync/missing/FPT?from_date=2024-01-01&to_date=2024-12-31"
```

**Parameters:**
- `symbol` (path): Mã cổ phiếu
- `from_date` (query, optional): Ngày bắt đầu
- `to_date` (query, optional): Ngày kết thúc

**Response:**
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
    "..."
  ]
}
```

**Lưu ý:** `missing_dates` chỉ trả về tối đa 100 ngày đầu tiên

---

## 🔧 Cấu hình

### Environment Variables (file `.env`)

```env
# Database connection string (Postgres)
DATABASE_URL=postgres://user:pass@host:port/db?sslmode=require

# Số năm dữ liệu cần đồng bộ mặc định (khi không truyền from_date)
DEFAULT_YEARS=5

# Số lượng workers tối đa khi chạy song song
MAX_WORKERS=8

# Số ngày tối đa trong 1 chunk khi fetch dữ liệu
CHUNK_DAYS=365
```

### Giải thích cấu hình:

**DEFAULT_YEARS:** 
- Khi không truyền `from_date`, hệ thống sẽ lấy dữ liệu từ `DEFAULT_YEARS` năm trước đến hôm nay
- VD: `DEFAULT_YEARS=5` → lấy dữ liệu 5 năm gần nhất

**MAX_WORKERS:**
- Giới hạn số mã được đồng bộ đồng thời khi `parallel=true`
- VD: `MAX_WORKERS=8` → tối đa 8 mã chạy cùng lúc
- Tăng con số này để nhanh hơn, nhưng có thể bị rate limit từ vnstock

**CHUNK_DAYS:**
- Khi khoảng thời gian dài (VD: 5 năm), hệ thống sẽ chia nhỏ thành các chunk
- VD: `CHUNK_DAYS=365` → mỗi lần fetch tối đa 365 ngày
- Giúp tránh timeout và xử lý dữ liệu hiệu quả hơn

---

## 📊 Database Schema

### Bảng `vni.stock_config`
Lưu danh sách các mã cổ phiếu cần theo dõi

```sql
CREATE TABLE vni.stock_config (
    symbol VARCHAR(20) PRIMARY KEY,     -- Mã CK (VD: FPT, VNM)
    industry VARCHAR(100),               -- Ngành (VD: Công nghệ)
    exchange VARCHAR(20),                -- Sàn (VD: HOSE, HNX)
    is_active BOOLEAN DEFAULT true      -- Có đồng bộ không?
);
```

**Ví dụ dữ liệu:**
```sql
INSERT INTO vni.stock_config (symbol, industry, exchange, is_active) 
VALUES 
    ('FPT', 'Technology', 'HOSE', true),
    ('VNM', 'Consumer Goods', 'HOSE', true),
    ('HPG', 'Steel', 'HOSE', false);
```

### Bảng `vni.stock_data`
Lưu dữ liệu giá OHLCV theo ngày

```sql
CREATE TABLE vni.stock_data (
    symbol VARCHAR(20) NOT NULL,        -- Mã CK
    trade_date DATE NOT NULL,           -- Ngày giao dịch
    open DECIMAL(18,2),                 -- Giá mở cửa
    high DECIMAL(18,2),                 -- Giá cao nhất
    low DECIMAL(18,2),                  -- Giá thấp nhất
    close DECIMAL(18,2),                -- Giá đóng cửa
    volume BIGINT,                      -- Khối lượng
    adj_close DECIMAL(18,2),            -- Giá điều chỉnh
    turn_over DECIMAL(18,2),            -- Giá trị giao dịch
    PRIMARY KEY (symbol, trade_date)
);

CREATE INDEX idx_stock_data_symbol_date ON vni.stock_data(symbol, trade_date);
```

---

## 🎯 Workflow Đồng Bộ

### Cách hệ thống xác định "ngày thiếu"

1. **Nhận tham số:**
   - `from_date` (nếu không có → `today - DEFAULT_YEARS*365`)
   - `to_date` (nếu không có → `today`)

2. **Lấy ngày đã có:**
   - Query `vni.stock_data` lấy tất cả `trade_date` của symbol trong khoảng

3. **Tạo danh sách ngày cần có:**
   - Sinh tất cả ngày từ `from_date` → `to_date`
   - Bỏ qua thứ 7, chủ nhật (để tối ưu)

4. **Tính missing:**
   ```
   missing_dates = all_dates - existing_dates
   ```

5. **Fetch & Upsert:**
   - Nếu `missing_dates` rỗng → skip
   - Nếu không → gọi vnstock lấy dữ liệu cho khoảng thời gian
   - Lọc giữ lại chỉ những ngày nằm trong `missing_dates`
   - UPSERT vào database

### Chunking Strategy

Khi khoảng thời gian dài (VD: 5 năm = 1825 ngày):

1. Chia thành các chunk nhỏ (mặc định 365 ngày/chunk)
2. Fetch từng chunk một
3. Gộp lại kết quả
4. Giúp tránh timeout và dễ xử lý lỗi

**Ví dụ:**
```
from_date = 2020-01-01
to_date   = 2024-12-31
CHUNK_DAYS = 365

→ Chunk 1: 2020-01-01 → 2020-12-31
→ Chunk 2: 2021-01-01 → 2021-12-31
→ Chunk 3: 2022-01-01 → 2022-12-31
→ Chunk 4: 2023-01-01 → 2023-12-31
→ Chunk 5: 2024-01-01 → 2024-12-31
```

---

## ⚡ Tối Ưu Hóa

### 1. Connection Pooling
```python
pool_size=10        # 10 kết nối thường trực
max_overflow=20     # Thêm 20 kết nối khi cần
```

### 2. Bulk Upsert
Thay vì insert từng row, dùng bulk insert với ON CONFLICT:
```sql
INSERT INTO vni.stock_data (symbol, trade_date, open, high, low, close, volume)
VALUES 
    ('FPT', '2024-01-01', 100, 105, 98, 103, 1000000),
    ('FPT', '2024-01-02', 103, 108, 102, 107, 1200000),
    ...
ON CONFLICT (symbol, trade_date) DO UPDATE SET
    open = EXCLUDED.open,
    high = EXCLUDED.high,
    low = EXCLUDED.low,
    close = EXCLUDED.close,
    volume = EXCLUDED.volume;
```

### 3. Retry với Exponential Backoff
```python
@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=10)
)
```
- Lần 1: Gọi ngay
- Lần 2: Đợi 2 giây
- Lần 3: Đợi 4 giây
- Lần 4: Đợi 8 giây (tối đa 10 giây)

### 4. Parallel Execution
```python
# Giới hạn 8 workers đồng thời
semaphore = asyncio.Semaphore(MAX_WORKERS)
```

---

## 🐛 Troubleshooting

### Lỗi: "Import vnstock could not be resolved"

**Nguyên nhân:** Thư viện vnstock chưa được cài hoặc không tương thích

**Giải pháp:**
```bash
# Thử cài lại
/home/huongtn/git/stock-api/.venv/bin/pip install vnstock --upgrade

# Nếu vẫn lỗi, thử vnstock3
/home/huongtn/git/stock-api/.venv/bin/pip install vnstock3
```

**Fallback tự động:** Code đã có fallback từ vnstock → vnstock3

---

### Lỗi: "Connection refused to database"

**Kiểm tra:**
1. DATABASE_URL có đúng không?
2. Có thêm `?sslmode=require` chưa?
3. Database có bật SSL không?

**Fix:**
```env
# Đúng
DATABASE_URL=postgres://user:pass@host:port/db?sslmode=require

# Sai (thiếu sslmode)
DATABASE_URL=postgres://user:pass@host:port/db
```

---

### Lỗi: "No data returned for symbol"

**Nguyên nhân:**
- Mã cổ phiếu không tồn tại
- Khoảng thời gian không có giao dịch
- vnstock API bị lỗi tạm thời

**Giải pháp:**
1. Kiểm tra mã có đúng không (VD: FPT chứ không phải fpt)
2. Thử lại sau vài phút
3. Check log để xem chi tiết lỗi

---

### Lỗi: "Too many requests" / Rate limit

**Nguyên nhân:** Gọi quá nhiều request đến vnstock

**Giải pháp:**
```env
# Giảm số workers
MAX_WORKERS=4  # (thay vì 8)

# Tăng chunk days để giảm số request
CHUNK_DAYS=730  # (2 năm/chunk)
```

Hoặc chạy tuần tự:
```bash
curl -X POST http://localhost:8000/sync/all \
  -H "Content-Type: application/json" \
  -d '{"parallel": false}'
```

---

## 📦 Deploy lên Render

### Bước 1: Push code lên GitHub
```bash
git init
git add .
git commit -m "Initial commit"
git remote add origin https://github.com/huongtn1112/stock-api.git
git push -u origin main
```

### Bước 2: Tạo Web Service trên Render
1. Đăng nhập vào [Render](https://render.com)
2. Click "New" → "Web Service"
3. Chọn repository `stock-api`
4. Render sẽ tự động detect `render.yaml`
5. Thêm environment variable:
   - Key: `DATABASE_URL`
   - Value: `postgres://app:***@***.aivencloud.com:22198/defaultdb?sslmode=require`
6. Click "Create Web Service"

### Bước 3: Cron Job tự động tạo
File `render.yaml` đã cấu hình Cron Job chạy hằng ngày lúc 22:00 UTC (05:00 sáng giờ VN)

**Cron schedule:**
```yaml
schedule: "0 22 * * *"  # 22:00 UTC = 05:00 ICT (UTC+7)
```

**Lệnh chạy:**
```python
# Đồng bộ tất cả mã, 5 năm gần nhất, chạy song song
async with async_session_maker() as s:
    results = await sync_all_symbols(s, from_date, to_date, parallel=True)
```

---

## 🧪 Testing

### Test thủ công
```bash
# 1. Health check
curl http://localhost:8000/health

# 2. Kiểm tra missing dates
curl "http://localhost:8000/sync/missing/FPT?from_date=2024-01-01&to_date=2024-01-10"

# 3. Sync 1 mã (test nhỏ)
curl -X POST http://localhost:8000/sync/symbol/FPT \
  -H "Content-Type: application/json" \
  -d '{"from_date":"2024-01-01","to_date":"2024-01-10"}'

# 4. Sync all (test lớn)
curl -X POST http://localhost:8000/sync/all \
  -H "Content-Type: application/json" \
  -d '{"parallel":true}'
```

### Test tự động
```bash
./test_api.sh
```

---

## 📝 Logs

### Format
```json
{
  "time": "2025-10-11 18:30:45",
  "level": "INFO",
  "message": "Syncing FPT from 2024-01-01 to 2024-12-31"
}
```

### Xem logs khi chạy local
```bash
tail -f logs/app.log  # (nếu config file logging)
# Hoặc xem trực tiếp trên terminal khi chạy server
```

### Xem logs trên Render
1. Vào dashboard Render
2. Click vào service
3. Click tab "Logs"

---

## 🎓 Best Practices

### 1. Chạy sync đầu tiên (backfill data)
```bash
# Sync toàn bộ 5 năm cho tất cả mã
curl -X POST http://localhost:8000/sync/all \
  -H "Content-Type: application/json" \
  -d '{"parallel":true}'
```

### 2. Sync hằng ngày (incremental)
```bash
# Chỉ sync ngày hôm nay
curl -X POST http://localhost:8000/sync/all \
  -H "Content-Type: application/json" \
  -d '{
    "from_date":"2024-10-11",
    "to_date":"2024-10-11",
    "parallel":true
  }'
```

### 3. Thêm mã mới vào config
```sql
INSERT INTO vni.stock_config (symbol, industry, exchange, is_active)
VALUES ('ACB', 'Banking', 'HOSE', true);
```

Rồi sync:
```bash
curl -X POST http://localhost:8000/sync/symbol/ACB \
  -H "Content-Type: application/json" \
  -d '{}'  # Sẽ lấy 5 năm mặc định
```

### 4. Tạm dừng sync 1 mã
```sql
UPDATE vni.stock_config 
SET is_active = false 
WHERE symbol = 'HPG';
```

---

## 🔐 Security Notes

1. **Không commit file `.env`:** Đã thêm vào `.gitignore`
2. **Dùng environment variables:** Tất cả secrets trong ENV
3. **SSL/TLS cho database:** `sslmode=require`
4. **CORS:** Hiện tại mở `*`, nên hạn chế trong production

---

## 📚 Tài liệu tham khảo

- [FastAPI Documentation](https://fastapi.tiangolo.com/)
- [SQLAlchemy 2.0](https://docs.sqlalchemy.org/en/20/)
- [vnstock Documentation](https://docs.vnstock.site/)
- [Render Documentation](https://render.com/docs)

---

## 🆘 Liên hệ & Hỗ trợ

Nếu gặp vấn đề, hãy:
1. Check logs để xem lỗi chi tiết
2. Tham khảo phần Troubleshooting
3. Tạo issue trên GitHub repository

---

**Chúc bạn đồng bộ dữ liệu thành công! 🎉**
