#!/bin/bash

################################################################################
# 3-YEAR BACKDATE SCRIPT - PRODUCTION SAFE & OPTIMIZED
#
# Purpose: Safely backdate 3 years of technical indicators
# Method: Batch processing to avoid overloading 1GB PostgreSQL
# Time: ~30-60 minutes for 92 stocks
#
# Usage:
#   ./scripts/backdate_3years.sh              # Interactive mode
#   ./scripts/backdate_3years.sh --auto       # Auto-run without confirmation
#   ./scripts/backdate_3years.sh --batch 20   # Custom batch size
################################################################################

set -e  # Exit on error

# Configuration (can be overridden by command line args)
BASE_URL="${BASE_URL:-http://localhost:8000}"
LOOKBACK_DAYS="${LOOKBACK_DAYS:-1095}"  # 3 years
BATCH_SIZE="${BATCH_SIZE:-10}"
SLEEP_BETWEEN_BATCHES="${SLEEP_BETWEEN_BATCHES:-5}"  # seconds
AUTO_RUN=false

# Parse command line arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --auto)
            AUTO_RUN=true
            shift
            ;;
        --batch)
            BATCH_SIZE="$2"
            shift 2
            ;;
        --lookback)
            LOOKBACK_DAYS="$2"
            shift 2
            ;;
        --url)
            BASE_URL="$2"
            shift 2
            ;;
        --help)
            echo "Usage: $0 [OPTIONS]"
            echo ""
            echo "Options:"
            echo "  --auto              Skip confirmation prompt"
            echo "  --batch SIZE        Batch size (default: 10)"
            echo "  --lookback DAYS     Lookback days (default: 1095 = 3 years)"
            echo "  --url URL           Base URL (default: http://localhost:8000)"
            echo "  --help              Show this help"
            echo ""
            echo "Examples:"
            echo "  $0                           # Interactive mode"
            echo "  $0 --auto                    # Auto-run"
            echo "  $0 --batch 20 --lookback 90  # 90 days, batch 20"
            exit 0
            ;;
        *)
            echo "Unknown option: $1"
            echo "Use --help for usage information"
            exit 1
            ;;
    esac
done

echo "================================================================================"
echo "🚀 3-YEAR BACKDATE SCRIPT - TECHNICAL INDICATORS"
echo "================================================================================"
echo "Configuration:"
echo "  - Base URL: $BASE_URL"
echo "  - Lookback: $LOOKBACK_DAYS days (~$((LOOKBACK_DAYS/365)) years)"
echo "  - Batch Size: $BATCH_SIZE symbols per batch"
echo "  - Sleep: $SLEEP_BETWEEN_BATCHES seconds between batches"
echo ""

# Health check
echo "🏥 Checking API health..."
if ! curl -sf "$BASE_URL/health" > /dev/null 2>&1; then
    echo "❌ ERROR: API is not responding at $BASE_URL"
    echo "   Please start the server first: uvicorn app.main:app --host 0.0.0.0 --port 8000"
    exit 1
fi
echo "✅ API is healthy"
echo ""

if [ "$AUTO_RUN" = false ]; then
    echo "⚠️  WARNING: This will take ~30-60 minutes!"
    echo "   Press Ctrl+C to cancel, or Enter to continue..."
    read
fi

# Get all active symbols from stock_config
echo ""
echo "📋 Step 1: Fetching active symbols from stock_config..."
echo "================================================================================"

# Get from database directly (FIXED SQL)
SYMBOLS=$(psql "postgres://app:AVNS_jH9k03rs5ef6FzZG0Qc@api-trade-huongtr1112.b.aivencloud.com:22198/app?sslmode=require" \
    -t -c "SELECT STRING_AGG(symbol, ',' ORDER BY symbol) FROM vni.stock_config WHERE is_active = true;" \
    2>/dev/null | tr -d ' \n' || echo "")

if [ -z "$SYMBOLS" ]; then
    echo "❌ ERROR: No active symbols found in stock_config"
    exit 1
fi

# Convert to array
IFS=',' read -ra SYMBOL_ARRAY <<< "$SYMBOLS"
TOTAL_SYMBOLS=${#SYMBOL_ARRAY[@]}

echo "✅ Found $TOTAL_SYMBOLS active symbols"
echo "   First 10: ${SYMBOL_ARRAY[@]:0:10}"
echo ""

# Calculate batches
TOTAL_BATCHES=$(( (TOTAL_SYMBOLS + BATCH_SIZE - 1) / BATCH_SIZE ))

echo "📊 Step 2: Processing in batches..."
echo "================================================================================"
echo "  - Total Symbols: $TOTAL_SYMBOLS"
echo "  - Batch Size: $BATCH_SIZE"
echo "  - Total Batches: $TOTAL_BATCHES"
echo ""

# Process batches
START_TIME=$(date +%s)
SUCCESSFUL_BATCHES=0
FAILED_BATCHES=0
TOTAL_SUCCESS_SYMBOLS=0
TOTAL_FAILED_SYMBOLS=0

for ((i=0; i<$TOTAL_BATCHES; i++)); do
    BATCH_NUM=$((i+1))
    START_IDX=$((i * BATCH_SIZE))
    END_IDX=$((START_IDX + BATCH_SIZE))
    
    # Get batch symbols
    BATCH_SYMBOLS=("${SYMBOL_ARRAY[@]:$START_IDX:$BATCH_SIZE}")
    BATCH_SYMBOLS_STR=$(IFS=,; echo "${BATCH_SYMBOLS[*]}")
    BATCH_COUNT=${#BATCH_SYMBOLS[@]}
    
    # Progress bar
    PROGRESS=$((BATCH_NUM * 100 / TOTAL_BATCHES))
    PROGRESS_BAR=$(printf "%-50s" $(printf '#%.0s' $(seq 1 $((PROGRESS / 2)))))
    
    echo ""
    echo "────────────────────────────────────────────────────────────────────────────────"
    echo "📦 Batch $BATCH_NUM/$TOTAL_BATCHES ($BATCH_COUNT symbols) [$PROGRESS%] [$PROGRESS_BAR]"
    echo "────────────────────────────────────────────────────────────────────────────────"
    echo "Symbols: $BATCH_SYMBOLS_STR"
    echo "Started: $(date '+%Y-%m-%d %H:%M:%S')"
    echo ""
    
    # Run backdate for this batch
    BATCH_START=$(date +%s)
    
    RESPONSE=$(curl -s -w "\n%{http_code}" "$BASE_URL/indicators/backdate?symbols=$BATCH_SYMBOLS_STR&lookback_days=$LOOKBACK_DAYS" 2>&1)
    HTTP_CODE=$(echo "$RESPONSE" | tail -n1)
    BODY=$(echo "$RESPONSE" | head -n-1)
    
    BATCH_END=$(date +%s)
    BATCH_DURATION=$((BATCH_END - BATCH_START))
    
    if [ "$HTTP_CODE" = "200" ]; then
        # Parse response with error handling
        SUCCESS_COUNT=$(echo "$BODY" | python3 -c "import sys, json; data=json.load(sys.stdin); print(data.get('results', {}).get('success', 0))" 2>/dev/null || echo "0")
        FAILED_COUNT=$(echo "$BODY" | python3 -c "import sys, json; data=json.load(sys.stdin); print(data.get('results', {}).get('failed', 0))" 2>/dev/null || echo "0")
        TOTAL_DURATION=$(echo "$BODY" | python3 -c "import sys, json; data=json.load(sys.stdin); print(data.get('results', {}).get('total_duration', 0))" 2>/dev/null || echo "0")
        
        echo "✅ SUCCESS (${BATCH_DURATION}s)"
        echo "   - Success: $SUCCESS_COUNT/$BATCH_COUNT symbols"
        echo "   - Failed: $FAILED_COUNT/$BATCH_COUNT symbols"
        echo "   - Duration: ${TOTAL_DURATION}s"
        
        SUCCESSFUL_BATCHES=$((SUCCESSFUL_BATCHES + 1))
        TOTAL_SUCCESS_SYMBOLS=$((TOTAL_SUCCESS_SYMBOLS + SUCCESS_COUNT))
        TOTAL_FAILED_SYMBOLS=$((TOTAL_FAILED_SYMBOLS + FAILED_COUNT))
        
        # Show failed symbols if any
        if [ "$FAILED_COUNT" -gt 0 ]; then
            echo "   ⚠️  Failed symbols in this batch:"
            echo "$BODY" | python3 -c "
import sys, json
try:
    data = json.load(sys.stdin)
    details = data.get('results', {}).get('details', {})
    for symbol, info in details.items():
        if info.get('status') == 'failed':
            print(f'      - {symbol}: {info.get(\"error\", \"Unknown error\")}')
except:
    pass
            " 2>/dev/null || echo "      (Could not parse error details)"
        fi
    else
        echo "❌ FAILED (HTTP $HTTP_CODE, ${BATCH_DURATION}s)"
        echo "Response: $BODY" | head -5
        FAILED_BATCHES=$((FAILED_BATCHES + 1))
        TOTAL_FAILED_SYMBOLS=$((TOTAL_FAILED_SYMBOLS + BATCH_COUNT))
    fi
    
    # Sleep between batches (except last)
    if [ $BATCH_NUM -lt $TOTAL_BATCHES ]; then
        echo ""
        echo "⏳ Sleeping ${SLEEP_BETWEEN_BATCHES}s before next batch..."
        sleep $SLEEP_BETWEEN_BATCHES
    fi
done

# Summary
END_TIME=$(date +%s)
TOTAL_DURATION=$((END_TIME - START_TIME))
TOTAL_MINUTES=$((TOTAL_DURATION / 60))
TOTAL_SECONDS=$((TOTAL_DURATION % 60))

echo ""
echo "================================================================================"
echo "📊 BACKDATE COMPLETE - SUMMARY"
echo "================================================================================"
echo "Total Symbols: $TOTAL_SYMBOLS"
echo "  - Successful: $TOTAL_SUCCESS_SYMBOLS"
echo "  - Failed: $TOTAL_FAILED_SYMBOLS"
echo ""
echo "Total Batches: $TOTAL_BATCHES"
echo "  - Successful: $SUCCESSFUL_BATCHES"
echo "  - Failed: $FAILED_BATCHES"
echo ""
echo "Total Duration: ${TOTAL_MINUTES}m ${TOTAL_SECONDS}s"
echo "Average: $((TOTAL_DURATION / TOTAL_BATCHES))s per batch"
echo ""

if [ $TOTAL_FAILED_SYMBOLS -eq 0 ]; then
    echo "🎉 ALL SYMBOLS COMPLETED SUCCESSFULLY!"
    EXIT_CODE=0
else
    echo "⚠️  $TOTAL_FAILED_SYMBOLS symbol(s) failed. Check logs above for details."
    EXIT_CODE=1
fi

echo ""
echo "📈 Verify Results:"
echo "================================================================================"
echo "Run this command to check database:"
echo ""
echo "psql \"postgres://app:AVNS_jH9k03rs5ef6FzZG0Qc@api-trade-huongtr1112.b.aivencloud.com:22198/app?sslmode=require\" -c \\"
echo "  \"SELECT "
echo "      COUNT(*) as total_records,"
echo "      COUNT(DISTINCT symbol) as symbols,"
echo "      COUNT(DISTINCT date) as dates,"
echo "      COUNT(DISTINCT indicator_name) as indicators,"
echo "      pg_size_pretty(pg_total_relation_size('vni.indicator_values')) as table_size"
echo "  FROM vni.indicator_values;\""
echo ""

exit $EXIT_CODE
