# VN Stock Sync API

API Python FastAPI để đồng bộ dữ liệu chứng khoán Việt Nam từ vnstock vào PostgreSQL.

## Tính năng

- ✅ Đồng bộ dữ liệu OHLCV cho các mã chứng khoán Việt Nam
- ✅ Tự động phát hiện và điền các ngày còn thiếu
- ✅ Hỗ trợ đồng bộ song song với giới hạn workers
- ✅ Bulk upsert với ON CONFLICT handling
- ✅ Retry logic với exponential backoff
- ✅ Chunking cho khoảng thời gian dài
- ✅ Sẵn sàng deploy lên Render (Web Service + Cron Job)

## Cấu trúc dự án

```
stock-api/
├── app/
│   ├── main.py              # FastAPI app chính
│   ├── settings.py          # Cấu hình từ ENV
│   ├── db.py                # Database connection
│   ├── models.py            # SQLAlchemy models
│   ├── crud.py              # CRUD operations
│   ├── deps.py              # Dependencies
│   ├── routers/
│   │   ├── health.py        # Health check
│   │   └── sync.py          # Sync endpoints
│   └── services/
│       ├── sync_service.py  # Sync logic
│       └── vnstock_client.py # VNStock client
├── requirements.txt
├── render.yaml              # Render deployment config
├── .env.example             # Environment variables template
└── README.md
```

## Cài đặt

### 1. Clone và setup môi trường

```bash
cd /home/huongtn/git/stock-api
cp .env.example .env
```

### 2. Chỉnh sửa file `.env`

```env
DATABASE_URL=postgres://app:***@***.aivencloud.com:22198/defaultdb?sslmode=require
DEFAULT_YEARS=5
MAX_WORKERS=8
CHUNK_DAYS=365
```

### 3. Cài đặt dependencies

```bash
pip install -r requirements.txt
```

### 4. Chạy server local

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

## API Endpoints

### Health Check
```bash
GET /health
```

### Đồng bộ 1 mã
```bash
POST /sync/symbol/{symbol}
Content-Type: application/json

{
  "from_date": "2023-01-01",
  "to_date": "2025-10-11"
}
```

Ví dụ:
```bash
curl -X POST http://localhost:8000/sync/symbol/FPT \
  -H "Content-Type: application/json" \
  -d '{"from_date":"2023-01-01","to_date":"2025-10-11"}'
```

### Đồng bộ tất cả mã active
```bash
POST /sync/all
Content-Type: application/json

{
  "from_date": "2023-01-01",
  "to_date": "2025-10-11",
  "parallel": true
}
```

Ví dụ:
```bash
curl -X POST http://localhost:8000/sync/all \
  -H "Content-Type: application/json" \
  -d '{"parallel":true}'
```

### Kiểm tra ngày thiếu (không fetch)
```bash
GET /sync/missing/{symbol}?from_date=2023-01-01&to_date=2025-10-11
```

Ví dụ:
```bash
curl http://localhost:8000/sync/missing/FPT?from_date=2023-01-01&to_date=2025-10-11
```

## Database Schema

### Bảng `vni.stock_config`
```sql
CREATE TABLE vni.stock_config (
    symbol VARCHAR(20) PRIMARY KEY,
    industry VARCHAR(100),
    exchange VARCHAR(20),
    is_active BOOLEAN DEFAULT true
);
```

### Bảng `vni.stock_data`
```sql
CREATE TABLE vni.stock_data (
    symbol VARCHAR(20) NOT NULL,
    trade_date DATE NOT NULL,
    open DECIMAL(18,2),
    high DECIMAL(18,2),
    low DECIMAL(18,2),
    close DECIMAL(18,2),
    volume BIGINT,
    adj_close DECIMAL(18,2),
    turn_over DECIMAL(18,2),
    PRIMARY KEY (symbol, trade_date)
);
```

## Deploy lên Render

1. Push code lên GitHub
2. Tạo Web Service mới trên Render, chọn repo
3. Render sẽ tự động detect `render.yaml`
4. Thêm environment variable `DATABASE_URL` trong Render dashboard
5. Deploy!

Cron job sẽ tự động chạy mỗi ngày lúc 22:00 UTC (05:00 sáng giờ VN).

## Logging

API sử dụng JSON logging format:
```json
{
  "time": "2025-10-11 12:34:56",
  "level": "INFO",
  "message": "Syncing FPT from 2023-01-01 to 2025-10-11"
}
```

## Tối ưu hóa

- ✅ Batch upsert với ON CONFLICT
- ✅ Connection pooling (10 connections, max overflow 20)
- ✅ Retry logic với exponential backoff
- ✅ Chunking theo CHUNK_DAYS (default 365 ngày)
- ✅ Parallel execution với semaphore giới hạn MAX_WORKERS
- ✅ Bỏ qua weekends khi tính missing dates

## Troubleshooting

### Lỗi vnstock
Nếu vnstock không hoạt động, code sẽ tự động fallback sang vnstock3.

### Lỗi database connection
Kiểm tra DATABASE_URL có đúng format và sslmode=require.

### Lỗi timeout
Tăng CHUNK_DAYS hoặc giảm MAX_WORKERS nếu bị rate limit.

## License

MIT
