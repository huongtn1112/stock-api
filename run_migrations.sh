#!/bin/bash
# ============================================================================
# Run Database Migrations for Stock-API
# ============================================================================
# Purpose: Apply schema changes to PostgreSQL database
# Usage: ./run_migrations.sh
# ============================================================================

set -e  # Exit on error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}Stock-API Database Migration${NC}"
echo -e "${GREEN}========================================${NC}"

# Check if .env exists
if [ ! -f .env ]; then
    echo -e "${RED}❌ Error: .env file not found${NC}"
    echo "Please create .env with DATABASE_URL"
    exit 1
fi

# Load environment variables
export $(cat .env | grep -v '^#' | xargs)

# Check DATABASE_URL
if [ -z "$DATABASE_URL" ]; then
    echo -e "${RED}❌ Error: DATABASE_URL not set in .env${NC}"
    exit 1
fi

echo -e "${YELLOW}📊 Database: ${DATABASE_URL%%@*}@***${NC}"
echo ""

# ============================================================================
# Step 1: Run SQL Migration
# ============================================================================

echo -e "${YELLOW}🔧 Step 1/3: Creating tables...${NC}"

# Extract connection params from DATABASE_URL
# Format: postgres://user:pass@host:port/db?sslmode=require

# Use psql to run migration
psql "$DATABASE_URL" -f migrations/001_create_trading_calendar_tables.sql

if [ $? -eq 0 ]; then
    echo -e "${GREEN}✅ Tables created successfully${NC}"
else
    echo -e "${RED}❌ Failed to create tables${NC}"
    exit 1
fi

echo ""

# ============================================================================
# Step 2: Populate Trading Calendar
# ============================================================================

echo -e "${YELLOW}🔧 Step 2/3: Populating trading calendar...${NC}"

python migrations/populate_trading_calendar.py

if [ $? -eq 0 ]; then
    echo -e "${GREEN}✅ Trading calendar populated${NC}"
else
    echo -e "${RED}❌ Failed to populate calendar${NC}"
    exit 1
fi

echo ""

# ============================================================================
# Step 3: Verify Migration
# ============================================================================

echo -e "${YELLOW}🔧 Step 3/3: Verifying migration...${NC}"

# Run verification queries
psql "$DATABASE_URL" <<EOF
\echo '📊 Trading Calendar Stats:'
SELECT 
    COUNT(*) as total_records,
    COUNT(CASE WHEN is_trading_day THEN 1 END) as trading_days,
    MIN(trade_date) as min_date,
    MAX(trade_date) as max_date
FROM vni.trading_calendar;

\echo ''
\echo '📊 Market Holidays Stats:'
SELECT 
    COUNT(*) as total_holidays,
    MIN(holiday_date) as first_holiday,
    MAX(holiday_date) as last_holiday
FROM vni.market_holidays;

\echo ''
\echo '📊 Indicator Cache Stats:'
SELECT 
    COUNT(*) as total_cache_entries
FROM vni.indicator_cache;
EOF

if [ $? -eq 0 ]; then
    echo -e "${GREEN}✅ Verification complete${NC}"
else
    echo -e "${RED}❌ Verification failed${NC}"
    exit 1
fi

echo ""
echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}✅ Migration Complete!${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""
echo -e "${YELLOW}Next steps:${NC}"
echo "1. Update indicator_service.py to use indicator_cache"
echo "2. Update sync services to use trading_calendar_db"
echo "3. Run unit tests: pytest tests/test_indicators.py"
echo "4. Run API tests: ./test_api.sh"
echo ""
