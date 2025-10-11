# Telegram Bot Setup Guide

## 🚀 Tạo Telegram Bot

### 1. Tạo Bot với BotFather
1. Mở Telegram và tìm **@BotFather**
2. Gửi lệnh: `/newbot`
3. Đặt tên cho bot (ví dụ: "Stock Sync Bot")
4. Đặt username cho bot (ví dụ: "stock_sync_bot")
5. BotFather sẽ trả về **Bot Token**

### 2. Tạo Group Chat
1. Tạo group mới trên Telegram
2. Thêm bot vào group
3. Gửi ít nhất 1 tin nhắn trong group

### 3. Lấy Chat ID
1. Gửi tin nhắn trong group
2. Truy cập: `https://api.telegram.org/bot<YOUR_BOT_TOKEN>/getUpdates`
3. Tìm `"chat":{"id":` - đây là Chat ID (số âm cho group)

## ⚙️ Cấu hình Environment Variables

Thêm vào file `.env`:

```bash
# Telegram Bot Configuration
TELEGRAM_BOT_TOKEN=8194903033:AAFDLiVzwExc2GCt20pNjIjvw0fRFSKsYE0
TELEGRAM_GROUP_CHAT_ID=-4964456479
```

## 🧪 Test Notifications

### Test từ API
```bash
curl -X POST http://localhost:8000/v1/sync/test-telegram
```

### Test từ Code
```python
from app.services.telegram_notifier import init_telegram_notifier, get_telegram_notifier
import asyncio

async def test():
    init_telegram_notifier("YOUR_BOT_TOKEN", "YOUR_CHAT_ID")
    notifier = get_telegram_notifier()
    await notifier.send_test_notification()

asyncio.run(test())
```

## 📱 Các loại thông báo

### 1. Test Notification
```
🧪 Telegram Notification Test

📅 Time: 2025-10-11 15:00:00
✅ Status: Configuration OK
🤖 Bot: Connected and ready
📢 Chat ID: -4964456479
```

### 2. Success Notification
```
🚀 Stock Sync Completed Successfully

📅 Time: 2025-10-11 15:00:00
📊 Summary:
• Total Symbols: 1500
• Success: 1450 ✅
• Errors: 25 ❌
• Records Inserted: 25000

📈 Success Rate: 96.67%
```

### 3. Error Notification
```
🚨 Stock Sync Failed

📅 Time: 2025-10-11 15:00:00
❌ Error: Database connection timeout

🔧 Action Required: Check server logs
📞 Contact: System Administrator
```

## 🔧 Troubleshooting

### Bot không gửi được tin nhắn
- Kiểm tra Bot Token có đúng không
- Đảm bảo bot đã được add vào group
- Gửi ít nhất 1 tin nhắn trong group trước

### Chat ID không đúng
- Sử dụng `/getUpdates` API để lấy Chat ID mới
- Chat ID của group luôn là số âm

### Network issues
- Đảm bảo server có thể truy cập internet
- Telegram API có thể bị rate limit nếu gửi quá nhiều

## 📊 Monitoring

### Logs
```bash
tail -f /var/log/stock-sync-daily.log
```

### API Health Check
```bash
curl http://localhost:8000/health
```

### Telegram Test
```bash
curl -X POST http://localhost:8000/v1/sync/test-telegram
```

## 🎯 Production Tips

1. **Rate Limiting**: Telegram có giới hạn 30 messages/minute
2. **Error Handling**: Luôn có fallback nếu Telegram fail
3. **Monitoring**: Theo dõi success/failure rates
4. **Backup**: Có email notifications làm backup

## 📞 Support

Nếu gặp vấn đề:
1. Check logs: `tail -f /var/log/stock-sync-daily.log`
2. Test API: `curl -X POST http://localhost:8000/v1/sync/test-telegram`
3. Verify credentials trong `.env`
4. Check network connectivity