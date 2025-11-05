#!/bin/bash
#
# 🚀 QUICK RECOVERY - Missing Data
# =================================
# 
# Script nhanh để recover missing data sau khi database bị off
#

set -e

echo ""
echo "╔══════════════════════════════════════════════════════════════╗"
echo "║  🚨 STOCK API - MISSING DATA QUICK RECOVERY                 ║"
echo "╚══════════════════════════════════════════════════════════════╝"
echo ""

# Colors
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
BLUE='\033[0;34m'
NC='\033[0m'

API_URL="${API_URL:-http://localhost:8000}"

echo -e "${BLUE}🔍 STEP 1: Health Check${NC}"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

# Check if API is running
if ! curl -s "$API_URL/health" > /dev/null 2>&1; then
    echo -e "${RED}❌ API is not running!${NC}"
    echo ""
    echo "Please start the API first:"
    echo "  cd /home/huongtn/git/stock-api"
    echo "  uvicorn app.main:app --reload"
    echo ""
    exit 1
fi

echo -e "${GREEN}✅ API is running${NC}"
echo ""

# Get health status
HEALTH=$(curl -s "$API_URL/health/detailed" 2>/dev/null || echo '{"overall_status":"unknown"}')
STATUS=$(echo "$HEALTH" | python3 -c "import sys, json; print(json.load(sys.stdin).get('overall_status', 'unknown'))" 2>/dev/null || echo "unknown")

echo -e "Database Status: ${STATUS}"

if [ "$STATUS" = "critical" ]; then
    echo -e "${RED}⚠️  CRITICAL ISSUES DETECTED${NC}"
elif [ "$STATUS" = "warning" ]; then
    echo -e "${YELLOW}⚠️  WARNINGS DETECTED${NC}"
elif [ "$STATUS" = "healthy" ]; then
    echo -e "${GREEN}✅ All systems healthy${NC}"
fi

echo ""
echo -e "${BLUE}🔍 STEP 2: Analyze Missing Data${NC}"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

if [ -f "scripts/check_missing_data.py" ]; then
    echo "Running analysis (last 30 days)..."
    echo ""
    python scripts/check_missing_data.py --days 30 2>/dev/null || echo "⚠️  Analysis failed (check if dependencies are installed)"
else
    echo -e "${YELLOW}⚠️  Analysis script not found, skipping...${NC}"
fi

echo ""
read -p "Do you want to proceed with data sync? (y/N): " -n 1 -r
echo ""

if [[ ! $REPLY =~ ^[Yy]$ ]]; then
    echo "Recovery cancelled."
    exit 0
fi

echo ""
echo -e "${BLUE}🔄 STEP 3: Sync Missing Data${NC}"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

# Ask for sync period
echo "How many years back to sync?"
echo "  1) Last 1 year (recommended)"
echo "  2) Last 6 months"
echo "  3) Last 3 months"
echo "  4) Custom"
read -p "Choose [1-4]: " CHOICE

case $CHOICE in
    1)
        YEARS=1
        ;;
    2)
        YEARS=0.5
        ;;
    3)
        YEARS=0.25
        ;;
    4)
        read -p "Enter years (decimal, e.g., 0.5): " YEARS
        ;;
    *)
        echo "Invalid choice, using default (1 year)"
        YEARS=1
        ;;
esac

# Ask for mode
echo ""
echo "Sync mode:"
echo "  1) Sequential (slower, safer for free tier) - RECOMMENDED"
echo "  2) Parallel (faster, may overload free tier)"
read -p "Choose [1-2]: " MODE_CHOICE

if [ "$MODE_CHOICE" = "2" ]; then
    PARALLEL="true"
    MAX_WORKERS=2
    MODE_NAME="parallel"
else
    PARALLEL="false"
    MAX_WORKERS=1
    MODE_NAME="sequential"
fi

echo ""
echo -e "${YELLOW}Configuration:${NC}"
echo "  Years back: $YEARS"
echo "  Mode: $MODE_NAME"
echo "  Max workers: $MAX_WORKERS"
echo ""

read -p "Proceed with sync? (y/N): " -n 1 -r
echo ""

if [[ ! $REPLY =~ ^[Yy]$ ]]; then
    echo "Sync cancelled."
    exit 0
fi

echo ""
echo -e "${YELLOW}⏳ Syncing... This may take several minutes...${NC}"
echo ""

# Calculate days
DAYS=$(echo "$YEARS * 365" | bc | cut -d'.' -f1)

# Run sync
RESPONSE_FILE="/tmp/sync_response_$(date +%Y%m%d_%H%M%S).json"

HTTP_CODE=$(curl -s -w "%{http_code}" -o "$RESPONSE_FILE" \
    -X POST "$API_URL/admin/sync-all-missing" \
    -H "Content-Type: application/json" \
    -d "{\"years_back\": ${YEARS}, \"parallel\": ${PARALLEL}, \"max_workers\": ${MAX_WORKERS}}")

if [ "$HTTP_CODE" = "200" ]; then
    echo -e "${GREEN}✅ Sync completed successfully!${NC}"
    echo ""
    
    # Show summary if jq is available
    if command -v jq &> /dev/null; then
        echo -e "${BLUE}📊 Summary:${NC}"
        echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
        
        TOTAL=$(jq -r '.summary.total_symbols' "$RESPONSE_FILE" 2>/dev/null || echo "N/A")
        SUCCESS=$(jq -r '.summary.success' "$RESPONSE_FILE" 2>/dev/null || echo "N/A")
        ERRORS=$(jq -r '.summary.errors' "$RESPONSE_FILE" 2>/dev/null || echo "N/A")
        INSERTED=$(jq -r '.summary.total_records_inserted' "$RESPONSE_FILE" 2>/dev/null || echo "N/A")
        SUCCESS_RATE=$(jq -r '.summary.success_rate' "$RESPONSE_FILE" 2>/dev/null || echo "N/A")
        
        echo "  Total symbols: $TOTAL"
        echo "  Success: $SUCCESS"
        echo "  Errors: $ERRORS"
        echo "  Records inserted: $INSERTED"
        echo "  Success rate: $SUCCESS_RATE"
        
        echo ""
    fi
    
    echo "Full response saved to: $RESPONSE_FILE"
    
    echo ""
    echo -e "${BLUE}🔍 STEP 4: Verify${NC}"
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    
    read -p "Run verification check? (Y/n): " -n 1 -r
    echo ""
    
    if [[ ! $REPLY =~ ^[Nn]$ ]]; then
        echo ""
        if [ -f "scripts/check_missing_data.py" ]; then
            python scripts/check_missing_data.py --days 30 2>/dev/null || echo "⚠️  Verification failed"
        else
            curl -s "$API_URL/health/detailed" | python3 -m json.tool 2>/dev/null || echo "⚠️  Verification failed"
        fi
    fi
    
    echo ""
    echo "╔══════════════════════════════════════════════════════════════╗"
    echo "║  ✅ RECOVERY COMPLETED SUCCESSFULLY                         ║"
    echo "╚══════════════════════════════════════════════════════════════╝"
    echo ""
    echo "Next steps:"
    echo "  1. Review the sync results in $RESPONSE_FILE"
    echo "  2. Check for any errors in the 'details' section"
    echo "  3. Setup automated sync to prevent future issues:"
    echo "     - See MISSING_DATA_RECOVERY.md for cron job examples"
    echo ""
    
else
    echo -e "${RED}❌ Sync failed with HTTP code: $HTTP_CODE${NC}"
    echo ""
    echo "Error details:"
    cat "$RESPONSE_FILE"
    echo ""
    exit 1
fi
