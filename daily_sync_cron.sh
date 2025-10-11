#!/bin/bash
# Daily Stock Data Sync Cron Job with Telegram Notifications
# Run this script daily to sync Vietnamese stock data

API_URL="http://localhost:8000"
ENDPOINT="/v1/sync/batch-daily"
LOG_FILE="/var/log/stock-sync-daily.log"

echo "=========================================" >> "$LOG_FILE"
echo "Daily Stock Sync - $(date)" >> "$LOG_FILE"
echo "=========================================" >> "$LOG_FILE"

# Make the API call
response=$(curl -s -w "\nHTTP_STATUS:%{http_code}" -X GET "${API_URL}${ENDPOINT}")

# Extract HTTP status
http_status=$(echo "$response" | grep "HTTP_STATUS:" | cut -d: -f2)
body=$(echo "$response" | sed '/HTTP_STATUS:/d')

# Log the response
echo "HTTP Status: $http_status" >> "$LOG_FILE"
echo "Response:" >> "$LOG_FILE"
echo "$body" | jq '.' >> "$LOG_FILE" 2>/dev/null || echo "$body" >> "$LOG_FILE"

# Check if successful
if [ "$http_status" -eq 200 ]; then
    # Extract key metrics
    success_rate=$(echo "$body" | jq -r '.summary.success_rate' 2>/dev/null || echo "N/A")
    total_inserted=$(echo "$body" | jq -r '.summary.total_records_inserted' 2>/dev/null || echo "N/A")
    total_symbols=$(echo "$body" | jq -r '.summary.total_symbols' 2>/dev/null || echo "N/A")
    success_count=$(echo "$body" | jq -r '.summary.success' 2>/dev/null || echo "N/A")
    error_count=$(echo "$body" | jq -r '.summary.errors' 2>/dev/null || echo "N/A")

    echo "✅ Sync completed successfully" >> "$LOG_FILE"
    echo "Success Rate: $success_rate" >> "$LOG_FILE"
    echo "Records Inserted: $total_inserted" >> "$LOG_FILE"
    echo "✅ Telegram notification sent automatically" >> "$LOG_FILE"

    # Optional: Log summary for monitoring
    echo "Summary: $total_symbols symbols, $success_count success, $error_count errors, $total_inserted records" >> "$LOG_FILE"

else
    echo "❌ Sync failed with HTTP $http_status" >> "$LOG_FILE"
    echo "Response: $body" >> "$LOG_FILE"
    echo "❌ Telegram error notification sent automatically" >> "$LOG_FILE"

    # Optional: Send additional alert (if Telegram fails)
    # You can add email notification here as backup
fi

echo "" >> "$LOG_FILE"