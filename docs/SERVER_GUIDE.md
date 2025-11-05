# VN Stock Sync API - Production Server Guide

## 🚀 Khởi động Server

### Cách 1: Sử dụng Script tự động (Khuyến nghị)
```bash
./start_server.sh
```

### Cách 2: Manual
```bash
source .venv/bin/activate
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

## 🛑 Dừng Server

```bash
# Dừng tất cả processes uvicorn
pkill -f 'uvicorn app.main:app'

# Hoặc tìm PID và kill
ps aux | grep uvicorn
kill <PID>
```

## 📊 Monitoring

### Xem logs real-time
```bash
tail -f server.log
```

### Health Check
```bash
curl http://localhost:8000/health
```

### API Documentation
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## 🔧 Troubleshooting

### Server không start
1. Kiểm tra virtual environment: `source .venv/bin/activate`
2. Kiểm tra dependencies: `pip list`
3. Xem logs: `cat server.log`

### Server shutdown khi có request
- **Nguyên nhân**: Khi chạy với `--reload` hoặc trong background mode của AI
- **Giải pháp**: Sử dụng `nohup` hoặc script `start_server.sh`

### Telegram notifications không hoạt động
1. Kiểm tra `.env` file có `TELEGRAM_BOT_TOKEN` và `TELEGRAM_GROUP_CHAT_ID`
2. Test manual: `curl http://localhost:8000/v1/sync/test-telegram`

## 📈 Key Endpoints

- `GET /health` - Health check
- `GET /v1/sync/batch-daily` - Daily batch sync với Telegram notifications
- `GET /admin/stats` - Database statistics
- `GET /docs` - API Documentation

## 🎯 Production Notes

- Server chạy trên port 8000
- CORS enabled cho tất cả origins
- Telegram notifications tự động gửi khi sync hoàn thành
- Logs được ghi vào `server.log`
- Server chạy persistently với `nohup`