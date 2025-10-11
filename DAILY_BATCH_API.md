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

## Optimizations
- **Early Exit**: Skips symbols with ≤20 missing dates that are >1 month old
- **Parallel Processing**: 3 concurrent workers for faster sync
- **Chunking**: Large date ranges split into manageable chunks
- **Resource Limits**: Optimized for free tier constraints

## Error Handling
- Returns HTTP 500 with error details on failure
- Continues processing other symbols if individual symbol fails
- Comprehensive logging for troubleshooting

## Production Notes
- No authentication required (consider adding for production)
- Designed for automated cron jobs
- Monitor response times and success rates
- Consider rate limiting for high-frequency calls