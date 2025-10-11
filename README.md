# VN Stock Sync API

🚀 **API Python FastAPI để đồng bộ dữ liệu chứng khoán Việt Nam tự động**

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.104+-00a393.svg)](https://fastapi.tiangolo.com)
[![vnstock 3.x](https://img.shields.io/badge/vnstock-3.x-green.svg)](https://vnstock.site)

---

## ✨ Tính năng

- ✅ **Tự động phát hiện dữ liệu thiếu** và điền vào database
- ✅ **Đồng bộ song song** với giới hạn workers tùy chỉnh
- ✅ **Bulk upsert** với PostgreSQL ON CONFLICT
- ✅ **Retry logic** với exponential backoff
- ✅ **API endpoint chính**: Sync TẤT CẢ dữ liệu thiếu chỉ với 1 lệnh
- ✅ **Thống kê database** real-time
- ✅ **Telegram Notifications**: Tự động thông báo kết quả sync
- ✅ **Sẵn sàng deploy** lên Render với Cron Job tự động

---

## 🎯 API Chính

### 🔥 Sync Tất Cả Dữ Liệu Thiếu

```bash
curl -X POST http://localhost:8000/admin/sync-all-missing \
  -H "Content-Type: application/json" \
  -d '{"years_back": 5, "parallel": true}'
```

**Chức năng:**
- Tự động lấy tất cả mã `is_active=true` từ `vni.stock_config`
- Kiểm tra dữ liệu thiếu trong khoảng thời gian
- Fetch và upsert dữ liệu từ vnstock
- Trả về báo cáo chi tiết

### 📱 Daily Batch Sync với Telegram Notifications

```bash
curl -X GET http://localhost:8000/v1/sync/batch-daily
```

**Chức năng:**
- Sync dữ liệu 1 năm gần nhất (tối ưu cho cron job)
- Tự động gửi thông báo Telegram khi hoàn thành
- Gửi cảnh báo khi có lỗi
- Hoàn hảo cho automation hàng ngày

---

## 🚀 Quick Start

```bash
# 1. Server đang chạy tại http://localhost:8000

# 2. Test nhanh
./quickstart.sh

# 3. Xem stats
curl http://localhost:8000/admin/stats

# 4. Sync tất cả dữ liệu thiếu
curl -X POST http://localhost:8000/admin/sync-all-missing \
  -H "Content-Type: application/json" \
  -d '{"parallel":true}'
```

---

## 📚 Tài Liệu

- **[API_DOCS.md](API_DOCS.md)** - Tài liệu API đầy đủ
- **[GUIDE.md](GUIDE.md)** - Hướng dẫn chi tiết
- **Swagger UI**: http://localhost:8000/docs

---

## 🗄️ Database Stats

- **100 mã** active
- **68,512 records** dữ liệu
- **Coverage**: ~10 năm

---

## 🔧 Key Endpoints

| Endpoint | Mô tả |
|----------|-------|
| **`POST /admin/sync-all-missing`** | **🔥 Sync tất cả dữ liệu thiếu** |
| **`GET /v1/sync/batch-daily`** | **📱 Daily sync với Telegram notifications** |
| `GET /admin/stats` | Thống kê database |
| `POST /sync/symbol/{symbol}` | Sync 1 mã |
| `POST /v1/sync/test-telegram` | Test Telegram notifications |

👉 **Chi tiết:** [API_DOCS.md](API_DOCS.md), [DAILY_BATCH_API.md](DAILY_BATCH_API.md)

---

## 📱 Telegram Notifications

API tự động gửi thông báo tới Telegram khi sync hoàn thành:

### ⚙️ Cấu hình

Thêm vào `.env`:
```bash
TELEGRAM_BOT_TOKEN=your_bot_token_from_botfather
TELEGRAM_GROUP_CHAT_ID=your_group_chat_id
```

### 📢 Thông báo

**Thành công:**
```
🚀 Stock Sync Completed Successfully
📊 Summary: 1500 symbols, 96.67% success, 25,000 records inserted
```

**Lỗi:**
```
🚨 Stock Sync Failed
❌ Error: Database connection timeout
🔧 Action Required: Check server logs
```

### 🧪 Test

```bash
curl -X POST http://localhost:8000/v1/sync/test-telegram
```

---

## ✅ Fixed Issues

- Database connection (defaultdb → app)
- Schema mapping (trade_date → date)
- vnstock 3.x integration
- Composite primary key

---

**Made with ❤️ for VN Stock Market** 🇻🇳📈
