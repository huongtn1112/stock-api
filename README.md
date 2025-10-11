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
| `GET /admin/stats` | Thống kê database |
| `POST /sync/symbol/{symbol}` | Sync 1 mã |

👉 **Chi tiết:** [API_DOCS.md](API_DOCS.md)

---

## ✅ Fixed Issues

- Database connection (defaultdb → app)
- Schema mapping (trade_date → date)
- vnstock 3.x integration
- Composite primary key

---

**Made with ❤️ for VN Stock Market** 🇻🇳📈
