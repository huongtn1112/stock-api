#!/bin/bash

# Test APIs after optimization
# Colors
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

BASE_URL="http://localhost:8000"

echo -e "${BLUE}╔════════════════════════════════════════════════════════════╗${NC}"
echo -e "${BLUE}║  Testing APIs After Indicator Optimization               ║${NC}"
echo -e "${BLUE}╚════════════════════════════════════════════════════════════╝${NC}"
echo ""

# Check if server is running
if ! curl -s ${BASE_URL}/health > /dev/null 2>&1; then
    echo -e "${RED}Error: Server not running on ${BASE_URL}${NC}"
    echo "Start server first: ./run_server.sh"
    exit 1
fi

echo -e "${GREEN}✓ Server is running${NC}"
echo ""

# Test 1: Health Check
echo -e "${BLUE}[1/7] Health Check API${NC}"
curl -s "${BASE_URL}/health" | jq '.' || echo "Failed"
echo ""

# Test 2: Database Health (Detailed)
echo -e "${BLUE}[2/7] Database Health Check${NC}"
curl -s "${BASE_URL}/health/database" | jq '{overall_status, checks: {connection: .checks.connection.status, freshness: .checks.data_freshness.status}}' || echo "Failed"
echo ""

# Test 3: Get Indicators for VCB (using old endpoint - should still work)
echo -e "${BLUE}[3/7] Get Indicators VCB (Last 7 Days)${NC}"
START_DATE=$(date -d "7 days ago" +%Y-%m-%d)
END_DATE=$(date +%Y-%m-%d)
echo "Query: ${BASE_URL}/api/indicators/VCB?start_date=${START_DATE}&end_date=${END_DATE}"
RESPONSE=$(curl -s "${BASE_URL}/api/indicators/VCB?start_date=${START_DATE}&end_date=${END_DATE}")
COUNT=$(echo "$RESPONSE" | jq '. | length')
echo -e "Total records: ${GREEN}${COUNT}${NC}"
echo "$RESPONSE" | jq '.[0:3]' 2>/dev/null || echo "No data"
echo ""

# Test 4: Get Specific Indicator (RSI 14)
echo -e "${BLUE}[4/7] Get RSI 14 for VCB${NC}"
curl -s "${BASE_URL}/api/indicators/VCB?indicator=rsi_14&start_date=${START_DATE}&end_date=${END_DATE}" | jq '.[0:5]' || echo "Failed"
echo ""

# Test 5: Get Multiple Symbols
echo -e "${BLUE}[5/7] Get Indicators for Multiple Symbols${NC}"
SYMBOLS="VCB,ACB,HPG"
curl -s "${BASE_URL}/api/indicators?symbols=${SYMBOLS}&start_date=${START_DATE}&end_date=${END_DATE}" | jq '. | length' || echo "Failed"
echo ""

# Test 6: Performance Test - Query Time
echo -e "${BLUE}[6/7] Performance Test (Query Response Time)${NC}"
echo "Testing 3 queries..."
for i in {1..3}; do
    START_TIME=$(date +%s%N)
    curl -s "${BASE_URL}/api/indicators/VCB?start_date=${START_DATE}&end_date=${END_DATE}" > /dev/null
    END_TIME=$(date +%s%N)
    DURATION=$(( (END_TIME - START_TIME) / 1000000 ))
    echo -e "  Query $i: ${GREEN}${DURATION}ms${NC}"
done
echo ""

# Test 7: Database Statistics
echo -e "${BLUE}[7/7] Database Statistics (Post-Optimization)${NC}"
PGPASSWORD='AVNS_jH9k03rs5ef6FzZG0Qc' psql -h api-trade-huongtr1112.b.aivencloud.com -p 22198 -U app -d app << 'EOF'
SELECT 
    'Old Table' as table_name,
    pg_size_pretty(pg_total_relation_size('vni.indicator_values')) as size,
    (SELECT COUNT(*) FROM vni.indicator_values) as row_count
UNION ALL
SELECT 
    'New Table (v2)' as table_name,
    pg_size_pretty(pg_total_relation_size('vni.indicator_values_v2')) as size,
    (SELECT COUNT(*) FROM vni.indicator_values_v2) as row_count
UNION ALL
SELECT 
    'Backup Table' as table_name,
    pg_size_pretty(pg_total_relation_size('vni.indicator_values_backup_20251105')) as size,
    (SELECT COUNT(*) FROM vni.indicator_values_backup_20251105) as row_count
UNION ALL
SELECT 
    'Dashboard MV' as table_name,
    pg_size_pretty(pg_total_relation_size('vni.mv_indicator_dashboard')) as size,
    (SELECT COUNT(*) FROM vni.mv_indicator_dashboard) as row_count;

-- Check indicator config
SELECT 
    category,
    COUNT(*) as indicator_count
FROM vni.indicator_config_v2
GROUP BY category
ORDER BY category;
EOF
echo ""

echo -e "${GREEN}╔════════════════════════════════════════════════════════════╗${NC}"
echo -e "${GREEN}║  All Tests Completed!                                     ║${NC}"
echo -e "${GREEN}╚════════════════════════════════════════════════════════════╝${NC}"
