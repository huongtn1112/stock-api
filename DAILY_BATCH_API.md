# Daily Batch Sync API

## Overview
The `/v1/sync/batch-daily` endpoint provides a simple GET API for daily cron job automation to sync Vietnamese stock data for the past year.

## Endpoint
```
GET /v1/sync/batch-daily
```

## Description
This endpoint automatically syncs all missing stock data for the past 1 year (365 days) with optimized settings for daily batch processing.

**Equivalent to:**
```bash
curl -X POST http://localhost:8000/admin/sync-all-missing \
  -H "Content-Type: application/json" \
  -d '{"years_back": 1, "parallel": true, "max_workers": 3}'
```

## Features
- ✅ **Automatic Date Range**: Past 1 year (365 days)
- ✅ **Parallel Processing**: 3 workers for optimal performance
- ✅ **Optimized for Free Tier**: Resource-efficient settings
- ✅ **Comprehensive Metrics**: Success rates, error counts, records inserted
- ✅ **Cron Job Ready**: Simple GET request, no authentication required
- ✅ **Telegram Notifications**: Automatic alerts on success/failure

## Response Format
```json
{
  "status": "completed",
  "summary": {
    "total_symbols": 1500,
    "success": 1450,
    "errors": 25,
    "no_data": 15,
    "up_to_date": 10,
    "skipped_old": 5,
    "total_records_inserted": 25000,
    "success_rate": "96.67%",
    "error_rate": "1.67%",
    "avg_records_per_symbol": 16.67,
    "date_range": {
      "from": "2024-10-11",
      "to": "2025-10-11",
      "years": 1
    },
    "optimization": {
      "parallel": true,
      "max_workers": 3,
      "note": "Daily batch optimized for cron jobs"
    }
  },
  "details": [...]
}
```

## Usage Examples

### Cron Job Setup
```bash
# Daily at 6 AM
0 6 * * * curl -X GET http://your-server:8000/v1/sync/batch-daily
```

### Manual Testing
```bash
curl -X GET http://localhost:8000/v1/sync/batch-daily
```

### With Logging
```bash
curl -X GET http://localhost:8000/v1/sync/batch-daily | jq '.summary'
```

## Metrics Explained
- `total_symbols`: Total active symbols processed
- `success`: Symbols synced successfully
- `errors`: Symbols with sync errors
- `no_data`: Symbols with no available data
- `up_to_date`: Symbols already up to date
- `skipped_old`: Symbols with few old missing dates (optimization)
- `total_records_inserted`: New records added to database
- `success_rate`: Percentage of successful syncs
- `avg_records_per_symbol`: Average new records per symbol

## Telegram Notifications

The API automatically sends notifications to Telegram when sync operations complete:

### Success Notification
When sync completes successfully, you'll receive a detailed summary:

```
🚀 Stock Sync Completed Successfully

📅 Time: 2025-10-11 14:30:00
📊 Summary:
• Total Symbols: 1500
• Success: 1450 ✅
• Errors: 25 ❌
• No Data: 15 📭
• Up to Date: 10 🔄
• Skipped Old: 5 ⏭️

💾 Records Inserted: 25000
📈 Success Rate: 96.67%
📊 Avg Records/Symbol: 16.7

📅 Date Range: 2024-10-11 → 2025-10-11
⚡ Optimization: Parallel processing with 3 workers
```

### Error Notification
When sync fails, you'll receive an alert with error details:

```
🚨 Stock Sync Failed

📅 Time: 2025-10-11 14:30:00
❌ Error: Database connection timeout

📋 Details:
• Status: Failed
• Endpoint: /v1/sync/batch-daily
• Timestamp: 2025-10-11 14:30:00

🔧 Action Required: Check server logs for detailed error information
📞 Contact: System Administrator
```

### Configuration
Set these environment variables to enable Telegram notifications:

```bash
TELEGRAM_BOT_TOKEN=your_bot_token_from_botfather
TELEGRAM_GROUP_CHAT_ID=your_group_chat_id
```

### Testing Notifications
Test your Telegram setup:

```bash
curl -X POST http://localhost:8000/v1/sync/test-telegram
```

## Error Handling
- Returns HTTP 500 with error details on failure
- Continues processing other symbols if individual symbol fails
- Comprehensive logging for troubleshooting

## Production Notes
- No authentication required (consider adding for production)
- Designed for automated cron jobs
- Monitor response times and success rates
- Consider rate limiting for high-frequency calls