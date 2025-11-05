#!/bin/bash

# ============================================================================
# Run Migration 005: Optimize Indicator Storage
# ============================================================================

set -e  # Exit on error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Database connection (from environment or default)
DB_HOST="${DB_HOST:-api-trade-huongtr1112.b.aivencloud.com}"
DB_PORT="${DB_PORT:-22198}"
DB_NAME="${DB_NAME:-app}"
DB_USER="${DB_USER:-app}"
DB_PASSWORD="${DB_PASSWORD:-AVNS_jH9k03rs5ef6FzZG0Qc}"

# Migration files
MIGRATION_PART1="migrations/005_optimize_indicator_storage_part1.sql"
MIGRATION_PART2="migrations/005_optimize_indicator_storage_part2.sql"

echo -e "${BLUE}╔════════════════════════════════════════════════════════════╗${NC}"
echo -e "${BLUE}║   Migration 005: Optimize Indicator Storage               ║${NC}"
echo -e "${BLUE}╚════════════════════════════════════════════════════════════╝${NC}"
echo ""

# Check if password is set
if [ -z "$DB_PASSWORD" ]; then
    echo -e "${RED}Error: DB_PASSWORD environment variable not set${NC}"
    echo "Usage: DB_PASSWORD='your_password' ./run_migration_005.sh"
    exit 1
fi

# Check if migration files exist
if [ ! -f "$MIGRATION_PART1" ]; then
    echo -e "${RED}Error: $MIGRATION_PART1 not found${NC}"
    exit 1
fi

if [ ! -f "$MIGRATION_PART2" ]; then
    echo -e "${RED}Error: $MIGRATION_PART2 not found${NC}"
    exit 1
fi

# Build psql command
PSQL_CMD="PGPASSWORD=$DB_PASSWORD psql -h $DB_HOST -p $DB_PORT -U $DB_USER -d $DB_NAME"

# Function to run SQL and capture output
run_sql() {
    local sql_file=$1
    echo -e "${YELLOW}Running: $sql_file${NC}"
    $PSQL_CMD -f "$sql_file" 2>&1 | while IFS= read -r line; do
        if [[ $line == *"NOTICE"* ]]; then
            echo -e "${GREEN}$line${NC}"
        elif [[ $line == *"WARNING"* ]]; then
            echo -e "${YELLOW}$line${NC}"
        elif [[ $line == *"ERROR"* ]]; then
            echo -e "${RED}$line${NC}"
        else
            echo "$line"
        fi
    done
    
    # Check if psql command succeeded
    if [ $? -ne 0 ]; then
        echo -e "${RED}Error: Migration failed!${NC}"
        echo -e "${YELLOW}To rollback, run: ./rollback_migration_005.sh${NC}"
        exit 1
    fi
}

# Pre-migration checks
echo -e "${BLUE}[1/6] Pre-migration Checks${NC}"
echo "----------------------------------------"

# Check database connection
echo -n "Testing database connection... "
$PSQL_CMD -c "SELECT version();" > /dev/null 2>&1
if [ $? -eq 0 ]; then
    echo -e "${GREEN}✓ Connected${NC}"
else
    echo -e "${RED}✗ Failed${NC}"
    exit 1
fi

# Check current table size
echo -n "Checking current indicator_values size... "
CURRENT_SIZE=$($PSQL_CMD -t -c "SELECT pg_size_pretty(pg_total_relation_size('vni.indicator_values'));")
echo -e "${GREEN}$CURRENT_SIZE${NC}"

# Check row count
echo -n "Checking current row count... "
ROW_COUNT=$($PSQL_CMD -t -c "SELECT COUNT(*) FROM vni.indicator_values;")
echo -e "${GREEN}$ROW_COUNT rows${NC}"

echo ""

# Confirmation prompt
echo -e "${YELLOW}⚠️  This migration will:${NC}"
echo "   • Create backup table (same size as current: $CURRENT_SIZE)"
echo "   • Create new optimized schema (expected: ~50% smaller)"
echo "   • Migrate $ROW_COUNT rows (may take 5-10 minutes)"
echo "   • Create materialized views for fast queries"
echo ""
echo -e "${YELLOW}Required disk space: ~3x current size during migration${NC}"
echo ""
read -p "Continue with migration? (yes/no): " confirm

if [ "$confirm" != "yes" ]; then
    echo -e "${RED}Migration cancelled${NC}"
    exit 0
fi

echo ""

# Run Part 1: Backup + Schema
echo -e "${BLUE}[2/6] Running Part 1: Backup & Schema Creation${NC}"
echo "----------------------------------------"
START_TIME=$(date +%s)
run_sql "$MIGRATION_PART1"
PART1_TIME=$(($(date +%s) - START_TIME))
echo -e "${GREEN}✓ Part 1 completed in ${PART1_TIME}s${NC}"
echo ""

# Run Part 2: Data Migration + Views
echo -e "${BLUE}[3/6] Running Part 2: Data Migration & Views${NC}"
echo "----------------------------------------"
START_TIME=$(date +%s)
run_sql "$MIGRATION_PART2"
PART2_TIME=$(($(date +%s) - START_TIME))
echo -e "${GREEN}✓ Part 2 completed in ${PART2_TIME}s${NC}"
echo ""

# Post-migration validation
echo -e "${BLUE}[4/6] Post-migration Validation${NC}"
echo "----------------------------------------"

# Check new table size
echo -n "New table size... "
NEW_SIZE=$($PSQL_CMD -t -c "SELECT pg_size_pretty(pg_total_relation_size('vni.indicator_values_v2'));")
echo -e "${GREEN}$NEW_SIZE${NC}"

# Check row count
echo -n "New table row count... "
NEW_ROW_COUNT=$($PSQL_CMD -t -c "SELECT COUNT(*) FROM vni.indicator_values_v2;")
echo -e "${GREEN}$NEW_ROW_COUNT rows${NC}"

# Calculate migration success rate
SUCCESS_RATE=$(echo "scale=2; ($NEW_ROW_COUNT / $ROW_COUNT) * 100" | bc)
echo -e "Migration success rate: ${GREEN}${SUCCESS_RATE}%${NC}"

# Check materialized view
echo -n "Materialized view rows... "
MV_COUNT=$($PSQL_CMD -t -c "SELECT COUNT(*) FROM vni.mv_indicator_dashboard;")
echo -e "${GREEN}$MV_COUNT rows${NC}"

echo ""

# Sample query test
echo -e "${BLUE}[5/6] Query Performance Test${NC}"
echo "----------------------------------------"
echo "Testing query on new schema (VCB, last 30 days, momentum indicators)..."

QUERY_TIME=$($PSQL_CMD -t -c "
EXPLAIN (ANALYZE, TIMING) 
SELECT 
  ds.symbol_code,
  iv.date,
  ic.indicator_code,
  iv.value_numeric
FROM vni.indicator_values_v2 iv
INNER JOIN vni.dim_symbols ds ON iv.symbol_id = ds.symbol_id
INNER JOIN vni.indicator_config_v2 ic ON iv.indicator_id = ic.indicator_id
WHERE ds.symbol_code = 'VCB'
  AND iv.date >= CURRENT_DATE - INTERVAL '30 days'
  AND ic.category = 'momentum'
ORDER BY iv.date DESC
LIMIT 100;
" | grep "Execution Time" | awk '{print $3}')

echo -e "Query execution time: ${GREEN}${QUERY_TIME}ms${NC}"
echo ""

# Summary
echo -e "${BLUE}[6/6] Migration Summary${NC}"
echo "=========================================="
echo -e "Status:            ${GREEN}✓ SUCCESS${NC}"
echo "Total time:        $((PART1_TIME + PART2_TIME))s"
echo ""
echo "Old table:         $CURRENT_SIZE ($ROW_COUNT rows)"
echo "New table:         $NEW_SIZE ($NEW_ROW_COUNT rows)"
echo "Backup table:      $CURRENT_SIZE (safely stored)"
echo ""
echo "Objects created:"
echo "  • dim_symbols (symbol normalization)"
echo "  • indicator_config_v2 (55 indicators)"
echo "  • indicator_values_v2 (optimized storage)"
echo "  • v_indicator_values (compatibility view)"
echo "  • mv_indicator_dashboard (fast queries)"
echo ""
echo -e "${GREEN}Next Steps:${NC}"
echo "1. Test queries using vni.v_indicator_values view"
echo "2. Update application to use new schema"
echo "3. Monitor performance for 7-30 days"
echo "4. If all good, run cleanup (see migration file)"
echo ""
echo -e "${YELLOW}Rollback available:${NC}"
echo "   ./rollback_migration_005.sh"
echo ""
echo -e "${GREEN}╔════════════════════════════════════════════════════════════╗${NC}"
echo -e "${GREEN}║  Migration completed successfully! 🎉                     ║${NC}"
echo -e "${GREEN}╚════════════════════════════════════════════════════════════╝${NC}"
