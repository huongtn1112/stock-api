#!/bin/bash

# ============================================================================
# Rollback Migration 005
# ============================================================================

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

# Database connection
DB_HOST="${DB_HOST:-api-trade-huongtr1112.b.aivencloud.com}"
DB_PORT="${DB_PORT:-22198}"
DB_NAME="${DB_NAME:-app}"
DB_USER="${DB_USER:-app}"
DB_PASSWORD="${DB_PASSWORD:-AVNS_jH9k03rs5ef6FzZG0Qc}"

ROLLBACK_FILE="migrations/005_rollback.sql"

echo -e "${RED}╔════════════════════════════════════════════════════════════╗${NC}"
echo -e "${RED}║   ROLLBACK Migration 005                                   ║${NC}"
echo -e "${RED}╚════════════════════════════════════════════════════════════╝${NC}"
echo ""

# Check password
if [ -z "$DB_PASSWORD" ]; then
    echo -e "${RED}Error: DB_PASSWORD not set${NC}"
    exit 1
fi

# Check rollback file
if [ ! -f "$ROLLBACK_FILE" ]; then
    echo -e "${RED}Error: $ROLLBACK_FILE not found${NC}"
    exit 1
fi

PSQL_CMD="PGPASSWORD=$DB_PASSWORD psql -h $DB_HOST -p $DB_PORT -U $DB_USER -d $DB_NAME"

# Warning
echo -e "${YELLOW}⚠️  WARNING: This will:${NC}"
echo "   • Drop all new tables (indicator_values_v2, dim_symbols, etc)"
echo "   • Drop materialized views"
echo "   • Keep backup table (indicator_values_backup_20251105)"
echo "   • Keep original table (indicator_values)"
echo ""
read -p "Are you sure you want to rollback? (yes/no): " confirm

if [ "$confirm" != "yes" ]; then
    echo -e "${GREEN}Rollback cancelled${NC}"
    exit 0
fi

echo ""
echo -e "${BLUE}Running rollback...${NC}"

$PSQL_CMD -f "$ROLLBACK_FILE"

if [ $? -eq 0 ]; then
    echo ""
    echo -e "${GREEN}✓ Rollback completed successfully${NC}"
    echo ""
    echo "Original schema has been restored."
    echo "Backup table still available: vni.indicator_values_backup_20251105"
else
    echo -e "${RED}✗ Rollback failed${NC}"
    exit 1
fi
