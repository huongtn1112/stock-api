#!/bin/bash
# Test script for intraday data collection
# Run this during trading hours (9:00-15:00 on weekdays)

set -e

API_URL="http://localhost:8000"
LOG_FILE="intraday_test_$(date +%Y%m%d_%H%M%S).log"

echo "==================================" | tee -a "$LOG_FILE"
echo "Intraday Data Collection Test" | tee -a "$LOG_FILE"
echo "Date: $(date)" | tee -a "$LOG_FILE"
echo "==================================" | tee -a "$LOG_FILE"
echo "" | tee -a "$LOG_FILE"

# Test symbols (liquid stocks with high trading volume)
SYMBOLS=("HPG" "VCB" "VHM" "VNM" "MSN")

echo "Testing ${#SYMBOLS[@]} symbols..." | tee -a "$LOG_FILE"
echo "" | tee -a "$LOG_FILE"

SUCCESS_COUNT=0
FAILED_COUNT=0

for symbol in "${SYMBOLS[@]}"; do
    echo "----------------------------------------" | tee -a "$LOG_FILE"
    echo "Testing: $symbol" | tee -a "$LOG_FILE"
    echo "Time: $(date +%H:%M:%S)" | tee -a "$LOG_FILE"
    
    # Call API
    RESPONSE=$(curl -s -X POST "$API_URL/intraday/sync/$symbol" \
        -H "Content-Type: application/json" \
        2>&1)
    
    # Parse response
    STATUS=$(echo "$RESPONSE" | jq -r '.status' 2>/dev/null || echo "error")
    RECORDS=$(echo "$RESPONSE" | jq -r '.records_count' 2>/dev/null || echo "0")
    MESSAGE=$(echo "$RESPONSE" | jq -r '.message' 2>/dev/null || echo "$RESPONSE")
    
    echo "Status: $STATUS" | tee -a "$LOG_FILE"
    echo "Records: $RECORDS" | tee -a "$LOG_FILE"
    echo "Message: $MESSAGE" | tee -a "$LOG_FILE"
    
    if [ "$STATUS" = "success" ]; then
        SUCCESS_COUNT=$((SUCCESS_COUNT + 1))
        
        # Validate record count
        if [ "$RECORDS" -lt 100 ]; then
            echo "⚠️  WARNING: Low record count! Expected >1000 for liquid stocks" | tee -a "$LOG_FILE"
        else
            echo "✅ SUCCESS: Fetched $RECORDS ticks" | tee -a "$LOG_FILE"
        fi
    else
        FAILED_COUNT=$((FAILED_COUNT + 1))
        echo "❌ FAILED" | tee -a "$LOG_FILE"
    fi
    
    echo "" | tee -a "$LOG_FILE"
    
    # Rate limiting: wait 6 seconds between requests
    sleep 6
done

echo "==================================" | tee -a "$LOG_FILE"
echo "Test Summary" | tee -a "$LOG_FILE"
echo "==================================" | tee -a "$LOG_FILE"
echo "Total symbols tested: ${#SYMBOLS[@]}" | tee -a "$LOG_FILE"
echo "Success: $SUCCESS_COUNT" | tee -a "$LOG_FILE"
echo "Failed: $FAILED_COUNT" | tee -a "$LOG_FILE"
echo "Log saved to: $LOG_FILE" | tee -a "$LOG_FILE"
echo "" | tee -a "$LOG_FILE"

# Database verification
echo "==================================" | tee -a "$LOG_FILE"
echo "Database Verification" | tee -a "$LOG_FILE"
echo "==================================" | tee -a "$LOG_FILE"

DB_URL="postgres://app:***@***.aivencloud.com:22198/app?sslmode=require"

for symbol in "${SYMBOLS[@]}"; do
    COUNT=$(psql "$DB_URL" -t -c "SELECT COUNT(*) FROM vni.stock_data_detail WHERE symbol='$symbol' AND DATE(trade_time) = CURRENT_DATE;" 2>/dev/null | tr -d ' ')
    
    if [ -n "$COUNT" ] && [ "$COUNT" -gt 0 ]; then
        echo "$symbol: $COUNT records in database" | tee -a "$LOG_FILE"
    else
        echo "$symbol: No records found" | tee -a "$LOG_FILE"
    fi
done

echo "" | tee -a "$LOG_FILE"
echo "Test completed at $(date)" | tee -a "$LOG_FILE"
