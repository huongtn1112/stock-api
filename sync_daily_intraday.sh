#!/bin/bash
# Daily intraday data sync script
# Run this at 15:15 every trading day via cron
# Crontab: 15 15 * * 1-5 /path/to/sync_daily_intraday.sh

set -e

API_URL="http://localhost:8000"
LOG_DIR="/home/huongtn/git/stock-api/logs"
LOG_FILE="$LOG_DIR/intraday_sync_$(date +%Y%m%d).log"

# Create log directory if not exists
mkdir -p "$LOG_DIR"

echo "==================================" | tee -a "$LOG_FILE"
echo "Daily Intraday Data Sync" | tee -a "$LOG_FILE"
echo "Date: $(date)" | tee -a "$LOG_FILE"
echo "==================================" | tee -a "$LOG_FILE"
echo "" | tee -a "$LOG_FILE"

# Check if today is a trading day
DAY_OF_WEEK=$(date +%u)
if [ "$DAY_OF_WEEK" -gt 5 ]; then
    echo "⏭️  Today is weekend, skipping sync" | tee -a "$LOG_FILE"
    exit 0
fi

# Get list of active symbols from database
DB_URL="postgres://app:***@***.aivencloud.com:22198/app?sslmode=require"

echo "📋 Fetching active symbols from database..." | tee -a "$LOG_FILE"
SYMBOLS=$(psql "$DB_URL" -t -c "SELECT symbol FROM vni.stock_data_detail_config WHERE is_active = true AND enable_intraday = true ORDER BY priority DESC, symbol;" 2>/dev/null | tr -d ' ')

if [ -z "$SYMBOLS" ]; then
    echo "⚠️  No active symbols found in stock_data_detail_config" | tee -a "$LOG_FILE"
    echo "ℹ️  Using default symbol list..." | tee -a "$LOG_FILE"
    SYMBOLS="HPG
VCB
VHM
VNM
MSN
VIC
FPT
MWG
VRE
CTG"
fi

SYMBOL_COUNT=$(echo "$SYMBOLS" | wc -l)
echo "✅ Found $SYMBOL_COUNT symbols to sync" | tee -a "$LOG_FILE"
echo "" | tee -a "$LOG_FILE"

SUCCESS_COUNT=0
FAILED_COUNT=0
TOTAL_RECORDS=0

# Sync each symbol
while IFS= read -r symbol; do
    [ -z "$symbol" ] && continue
    
    echo "----------------------------------------" | tee -a "$LOG_FILE"
    echo "⏳ Syncing: $symbol" | tee -a "$LOG_FILE"
    echo "Time: $(date +%H:%M:%S)" | tee -a "$LOG_FILE"
    
    START_TIME=$(date +%s)
    
    # Call API
    RESPONSE=$(curl -s -X POST "$API_URL/intraday/sync/$symbol" \
        -H "Content-Type: application/json" \
        -w "\nHTTP_CODE:%{http_code}" \
        2>&1)
    
    HTTP_CODE=$(echo "$RESPONSE" | grep "HTTP_CODE:" | cut -d: -f2)
    BODY=$(echo "$RESPONSE" | grep -v "HTTP_CODE:")
    
    # Parse response
    STATUS=$(echo "$BODY" | jq -r '.status' 2>/dev/null || echo "error")
    RECORDS=$(echo "$BODY" | jq -r '.records_count' 2>/dev/null || echo "0")
    MESSAGE=$(echo "$BODY" | jq -r '.message' 2>/dev/null || echo "$BODY")
    
    END_TIME=$(date +%s)
    DURATION=$((END_TIME - START_TIME))
    
    echo "HTTP Code: $HTTP_CODE" | tee -a "$LOG_FILE"
    echo "Status: $STATUS" | tee -a "$LOG_FILE"
    echo "Records: $RECORDS" | tee -a "$LOG_FILE"
    echo "Duration: ${DURATION}s" | tee -a "$LOG_FILE"
    echo "Message: $MESSAGE" | tee -a "$LOG_FILE"
    
    if [ "$STATUS" = "success" ]; then
        SUCCESS_COUNT=$((SUCCESS_COUNT + 1))
        TOTAL_RECORDS=$((TOTAL_RECORDS + RECORDS))
        echo "✅ SUCCESS" | tee -a "$LOG_FILE"
    else
        FAILED_COUNT=$((FAILED_COUNT + 1))
        echo "❌ FAILED" | tee -a "$LOG_FILE"
        
        # Log error details
        ERROR=$(echo "$BODY" | jq -r '.error' 2>/dev/null || echo "Unknown")
        echo "Error: $ERROR" | tee -a "$LOG_FILE"
    fi
    
    echo "" | tee -a "$LOG_FILE"
    
    # Rate limiting: 6 seconds between requests (intraday_rate_limiter: 5 req/60s = 12s per req, use 6s for safety)
    sleep 6
    
done <<< "$SYMBOLS"

echo "==================================" | tee -a "$LOG_FILE"
echo "Sync Summary" | tee -a "$LOG_FILE"
echo "==================================" | tee -a "$LOG_FILE"
echo "Total symbols: $SYMBOL_COUNT" | tee -a "$LOG_FILE"
echo "Success: $SUCCESS_COUNT" | tee -a "$LOG_FILE"
echo "Failed: $FAILED_COUNT" | tee -a "$LOG_FILE"
echo "Total records: $TOTAL_RECORDS" | tee -a "$LOG_FILE"
echo "Completion time: $(date)" | tee -a "$LOG_FILE"
echo "" | tee -a "$LOG_FILE"

# Database statistics
echo "==================================" | tee -a "$LOG_FILE"
echo "Database Statistics (Today)" | tee -a "$LOG_FILE"
echo "==================================" | tee -a "$LOG_FILE"

STATS=$(psql "$DB_URL" -t -c "
    SELECT 
        COUNT(DISTINCT symbol) as symbols,
        COUNT(*) as total_ticks,
        SUM(volume) as total_volume
    FROM vni.stock_data_detail 
    WHERE DATE(trade_time) = CURRENT_DATE;
" 2>/dev/null)

echo "Today's data: $STATS" | tee -a "$LOG_FILE"
echo "" | tee -a "$LOG_FILE"

# Check for errors in sync_log
ERROR_COUNT=$(psql "$DB_URL" -t -c "
    SELECT COUNT(*) 
    FROM vni.sync_log 
    WHERE sync_type = 'intraday' 
      AND sync_date = CURRENT_DATE 
      AND status = 'error';
" 2>/dev/null | tr -d ' ')

if [ "$ERROR_COUNT" -gt 0 ]; then
    echo "⚠️  WARNING: $ERROR_COUNT errors found in sync_log" | tee -a "$LOG_FILE"
    echo "Run this query to see details:" | tee -a "$LOG_FILE"
    echo "SELECT * FROM vni.sync_log WHERE sync_type='intraday' AND sync_date=CURRENT_DATE AND status='error';" | tee -a "$LOG_FILE"
else
    echo "✅ No errors in sync_log" | tee -a "$LOG_FILE"
fi

echo "" | tee -a "$LOG_FILE"
echo "Log saved to: $LOG_FILE" | tee -a "$LOG_FILE"

# Send notification (optional - uncomment if you have notification system)
# if [ $FAILED_COUNT -gt 0 ]; then
#     curl -X POST "YOUR_WEBHOOK_URL" \
#         -H "Content-Type: application/json" \
#         -d "{\"text\": \"⚠️ Intraday sync completed with $FAILED_COUNT failures\"}"
# fi

exit 0
