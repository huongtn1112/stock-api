#!/bin/bash
#
# 🔄 Sync Missing Data Helper Script
# ===================================
#
# Tuân thủ nguyên tắc vàng:
# 1. Đơn nhiệm: Chỉ sync missing data
# 2. Config-driven: Configurable params
# 3. Logging chuẩn: Output structured
# 4. Error handling: Check all steps
#
# Purpose:
#   Helper script để sync missing data một cách dễ dàng.
#   Wrapper around admin API endpoints.
#
# Usage:
#   ./scripts/sync_missing_data.sh              # Default: 1 year, parallel
#   ./scripts/sync_missing_data.sh 2            # Sync 2 years back
#   ./scripts/sync_missing_data.sh 1 sequential # Sync 1 year, sequential

set -e  # Exit on error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Configuration
API_URL="${API_URL:-http://localhost:8000}"
YEARS_BACK="${1:-1}"
PARALLEL="${2:-parallel}"
MAX_WORKERS="${3:-2}"

# Convert parallel to boolean
if [ "$PARALLEL" = "parallel" ]; then
    PARALLEL_BOOL="true"
else
    PARALLEL_BOOL="false"
fi

echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${BLUE}🔄 Stock Data Sync - Missing Data Recovery${NC}"
echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo ""
echo -e "${YELLOW}Configuration:${NC}"
echo -e "  API URL: ${API_URL}"
echo -e "  Years back: ${YEARS_BACK}"
echo -e "  Mode: ${PARALLEL} (${PARALLEL_BOOL})"
echo -e "  Max workers: ${MAX_WORKERS}"
echo ""

# Step 1: Check API health
echo -e "${BLUE}[1/3]${NC} Checking API health..."
HEALTH_RESPONSE=$(curl -s "${API_URL}/health" || echo '{"status":"error"}')
HEALTH_STATUS=$(echo "$HEALTH_RESPONSE" | grep -o '"status":"[^"]*"' | cut -d'"' -f4)

if [ "$HEALTH_STATUS" = "ok" ]; then
    echo -e "${GREEN}✅ API is healthy${NC}"
else
    echo -e "${RED}❌ API health check failed${NC}"
    echo "Response: $HEALTH_RESPONSE"
    exit 1
fi

# Step 2: Check database health
echo ""
echo -e "${BLUE}[2/3]${NC} Checking database health..."
DB_HEALTH=$(curl -s "${API_URL}/health/database?detailed=true" || echo '{"status":"error"}')
DB_STATUS=$(echo "$DB_HEALTH" | grep -o '"overall_status":"[^"]*"' | cut -d'"' -f4)

if [ -z "$DB_STATUS" ]; then
    DB_STATUS=$(echo "$DB_HEALTH" | grep -o '"status":"[^"]*"' | head -1 | cut -d'"' -f4)
fi

echo -e "  Database status: ${DB_STATUS}"

if [ "$DB_STATUS" = "critical" ]; then
    echo -e "${RED}⚠️  Warning: Database has critical issues${NC}"
    echo "Continue anyway? (y/N)"
    read -r CONTINUE
    if [ "$CONTINUE" != "y" ] && [ "$CONTINUE" != "Y" ]; then
        echo "Aborted by user"
        exit 1
    fi
elif [ "$DB_STATUS" = "warning" ]; then
    echo -e "${YELLOW}⚠️  Database has warnings${NC}"
fi

# Step 3: Run sync
echo ""
echo -e "${BLUE}[3/3]${NC} Syncing missing data..."
echo -e "${YELLOW}This may take several minutes...${NC}"
echo ""

SYNC_PAYLOAD="{\"years_back\": ${YEARS_BACK}, \"parallel\": ${PARALLEL_BOOL}, \"max_workers\": ${MAX_WORKERS}}"

# Save response to file for analysis
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
RESPONSE_FILE="/tmp/sync_response_${TIMESTAMP}.json"

HTTP_CODE=$(curl -s -w "%{http_code}" -o "$RESPONSE_FILE" \
    -X POST "${API_URL}/admin/sync-all-missing" \
    -H "Content-Type: application/json" \
    -d "$SYNC_PAYLOAD")

if [ "$HTTP_CODE" = "200" ]; then
    echo -e "${GREEN}✅ Sync completed successfully${NC}"
    echo ""
    
    # Parse and display summary
    if command -v jq &> /dev/null; then
        echo -e "${BLUE}📊 Summary:${NC}"
        jq -r '.summary | to_entries | .[] | "  \(.key): \(.value)"' "$RESPONSE_FILE" 2>/dev/null || cat "$RESPONSE_FILE"
    else
        echo "Response saved to: $RESPONSE_FILE"
        echo "(Install 'jq' for formatted output)"
        cat "$RESPONSE_FILE"
    fi
    
    echo ""
    echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
    echo -e "${GREEN}✅ Mission accomplished!${NC}"
    echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
else
    echo -e "${RED}❌ Sync failed with HTTP code: $HTTP_CODE${NC}"
    echo "Response:"
    cat "$RESPONSE_FILE"
    exit 1
fi

echo ""
echo "Full response saved to: $RESPONSE_FILE"
