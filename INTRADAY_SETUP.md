# Intraday Data Feature - Setup Guide

## Overview

Đã thêm tính năng lấy dữ liệu intraday (tick-by-tick) và realtime price cho stock-api.

### Các bảng mới

1. **stock_data_detail_config**: Cấu hình symbols cần lấy intraday data
2. **stock_data_detail**: Lưu dữ liệu tick-by-tick theo từng lệnh
3. **stock_realtime_price**: Lưu giá real-time hiện tại
4. **sync_log**: Log lịch sử sync

## Bước 1: Chạy Migration

Kết nối PostgreSQL và chạy migration SQL:

```bash
# Option 1: Sử dụng psql
psql "postgres://app:***@api-trade-huongtr1112.b.aivencloud.com:22198/app?sslmode=require" -f migrations/002_add_intraday_tables.sql

# Option 2: Copy & paste vào database client của bạn
# Mở file migrations/002_add_intraday_tables.sql và chạy từng đoạn SQL
```

## Bước 2: Thêm Config cho Symbols

Sau khi tạo bảng, thêm config cho các symbols muốn lấy intraday data:

```sql
-- Thêm config cho 3 symbols quan trọng
INSERT INTO vni.stock_data_detail_config 
(symbol, is_active, enable_intraday, enable_realtime, priority, notes)
VALUES 
('VCB', true, true, true, 100, 'Vietcombank - High priority'),
('VHM', true, true, true, 90, 'Vinhomes'),
('VNM', true, true, false, 80, 'Vinamilk - Intraday only');
```

## Bước 3: Test API

### 3.1. Sync intraday data cho 1 symbol ngày hôm nay

```bash
# Nếu hôm nay là ngày giao dịch
curl -X POST "http://localhost:8000/intraday/sync/VCB"

# Hoặc chỉ định ngày cụ thể
curl -X POST "http://localhost:8000/intraday/sync/VCB" \
  -H "Content-Type: application/json" \
  -d '{"trade_date": "2024-01-15"}'
```

Response:
```json
{
  "symbol": "VCB",
  "trade_date": "2024-01-15",
  "status": "success",
  "records_count": 1234,
  "message": "Successfully synced 1234 tick records"
}
```

### 3.2. Query intraday data đã lưu

```bash
# Lấy tất cả ticks trong ngày
curl "http://localhost:8000/intraday/VCB?trade_date=2024-01-15"

# Lấy ticks trong khoảng thời gian
curl "http://localhost:8000/intraday/VCB?trade_date=2024-01-15&from_time=09:00:00&to_time=10:00:00"
```

Response:
```json
[
  {
    "symbol": "VCB",
    "trade_time": "2024-01-15T09:05:23",
    "price": 85.50,
    "volume": 1000,
    "change_percent": 0.35,
    "side": "BUY",
    "match_type": "ATO",
    "accumulated_volume": 15000
  },
  ...
]
```

### 3.3. Sync realtime price

```bash
# Sync 1 symbol
curl -X POST "http://localhost:8000/intraday/realtime/sync/VCB"

# Sync tất cả symbols có enable_realtime=true
curl -X POST "http://localhost:8000/intraday/realtime/sync"

# Sync danh sách symbols cụ thể
curl -X POST "http://localhost:8000/intraday/realtime/sync?symbols=VCB&symbols=VHM&symbols=VNM"
```

Response:
```json
{
  "symbol": "VCB",
  "last_price": 85.80,
  "last_volume": 500,
  "last_time": "2024-01-15T14:45:32",
  "reference_price": 85.50,
  "ceiling_price": 89.80,
  "floor_price": 81.30,
  "open_price": 85.20,
  "high_price": 86.10,
  "low_price": 84.90,
  "total_volume": 1234567,
  "bid_price_1": 85.70,
  "bid_volume_1": 2000,
  "ask_price_1": 85.90,
  "ask_volume_1": 1500,
  "change_value": 0.30,
  "change_percent": 0.35,
  "updated_at": "2024-01-15T14:45:35"
}
```

### 3.4. Query realtime price đã lưu

```bash
curl "http://localhost:8000/intraday/realtime/VCB"
```

## Bước 4: Kiểm tra Sync Log

```sql
-- Xem lịch sử sync
SELECT * FROM vni.sync_log 
WHERE sync_type = 'intraday'
ORDER BY created_at DESC
LIMIT 10;

-- Kiểm tra số lượng tick records
SELECT symbol, DATE(trade_time) as trade_date, COUNT(*) as tick_count
FROM vni.stock_data_detail
GROUP BY symbol, DATE(trade_time)
ORDER BY trade_date DESC, tick_count DESC;
```

## Rate Limiting

API đã implement rate limiting để tránh bị VCI chặn:

- **Daily OHLCV**: 10 requests/60s, min 3s interval
- **Intraday data**: 5 requests/60s, min 5s interval

Nếu gặp error "Rate limit exceeded", API sẽ tự động retry sau một khoảng thời gian.

## API Endpoints Summary

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/intraday/sync/{symbol}` | Sync tick data cho 1 symbol |
| GET | `/intraday/{symbol}` | Query tick data đã lưu |
| GET | `/intraday/realtime/{symbol}` | Get realtime price đã lưu |
| POST | `/intraday/realtime/sync` | Sync realtime prices (batch) |
| POST | `/intraday/realtime/sync/{symbol}` | Sync realtime price (single) |

## Troubleshooting

### 1. Migration lỗi "schema vni does not exist"

```sql
CREATE SCHEMA IF NOT EXISTS vni;
```

### 2. Lỗi "No intraday data available"

- Kiểm tra xem ngày có phải ngày giao dịch không
- Vnstock có thể không có data cho ngày quá cũ hoặc quá mới

### 3. Rate limit exceeded

- Đợi 24 giây theo message error
- Giảm số lượng symbols sync cùng lúc
- Tăng thời gian delay giữa các requests trong code

### 4. Connection pool exhausted

- Giảm số lượng workers trong settings.py
- Tăng pool_size nếu server có đủ RAM

## Next Steps

1. **Background Job**: Tạo scheduled job tự động sync intraday data mỗi ngày
2. **WebSocket**: Thêm WebSocket để stream real-time prices
3. **Dashboard**: Tạo dashboard hiển thị tick-by-tick charts
4. **Alerts**: Thêm hệ thống alert khi giá thay đổi đột ngột

## Questions?

Mọi thắc mắc về intraday data, realtime prices, hoặc rate limiting, hãy hỏi!
