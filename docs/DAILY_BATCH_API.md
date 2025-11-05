# Daily Batch Sync API

## Overview
The `/v1/sync/batch-daily` endpoint provides a timeout-safe API for daily cron job automation to sync Vietnamese stock data.

## Endpoint
```
GET /v1/sync/batch-daily
```

## Description
This endpoint **immediately returns** with status 200 and starts the sync process in the background. This prevents timeout issues in cron jobs with 30-second limits.

**Key Features:**
- ✅ **Immediate Response**: Returns in <1 second (avoids timeouts)
- ✅ **Background Processing**: Sync runs asynchronously
## Features
- ✅ **Automatic Date Range**: Past 1 year (365 days)
- ✅ **Parallel Processing**: 3 workers for optimal performance
- ✅ **Optimized for Free Tier**: Resource-efficient settings
- ✅ **Concise Response**: Summary metrics only (no verbose details)
- ✅ **Cron Job Ready**: Simple GET request, no authentication required
- ✅ **Telegram Notifications**: Start, completion, and error alerts
- ✅ **Smart Refetch**: Automatically refetches data when high missing rates detected
- ✅ **Timeout Safe**: Perfect for cron jobs with time limits

## Response Format
```json
{
  "status": "accepted",
  "message": "Daily batch sync started in background",
  "timestamp": "2025-10-11",
  "note": "Check Telegram for completion notifications"
}
```

**Note**: This endpoint returns immediately. The actual sync runs in background and results are sent via Telegram notifications.

## Background Processing

The sync operation runs asynchronously in the background:

1. **Immediate Response**: Endpoint returns in <1 second
2. **Background Sync**: Data synchronization continues in background task
3. **Telegram Alerts**: Notifications sent for start, completion, and errors
4. **No Blocking**: Cron jobs won't timeout waiting for completion

## Smart Refetch Logic

The API includes intelligent missing data detection that automatically triggers refetch operations:

### Refetch Triggers
- **High Missing in Last Year**: >20 missing trading days → Refetch entire last year
- **High Missing in Last Month**: >1 missing trading day → Refetch entire last month

### How It Works
1. **Initial Check**: Count missing trading days in recent periods
2. **Threshold Evaluation**: Compare against smart thresholds
3. **Automatic Refetch**: If triggered, expand date range and fetch missing data
4. **Optimization Bypass**: Skip normal "old data" optimization when refetch is needed

### Benefits
- ✅ **Data Completeness**: Ensures recent data gaps are filled automatically
- ✅ **Proactive Recovery**: Catches and fixes data quality issues early
- ✅ **Zero Configuration**: Works automatically without manual intervention
- ✅ **Resource Efficient**: Only refetches when necessary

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

The API automatically sends notifications to Telegram at different stages:

### Start Notification
When sync begins in background, you'll receive:
```
🚀 Daily Batch Sync Started

📅 Date Range: 2024-10-11 → 2025-10-11
⚡ Mode: Parallel (3 workers)
⏰ Started at: 2025-10-11

Sync will complete in background...
```

### Success Notification
When sync completes successfully, you'll receive detailed summary:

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