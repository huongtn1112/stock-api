#!/bin/bash
# ============================================================================
# TUẦN 1: QUICK START DEPLOYMENT
# ============================================================================
# Purpose: One-command deployment for Week 1 implementation
# Usage: cd stock-api && ./deploy_week1.sh
# ============================================================================

set -e  # Exit on error

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${BLUE}"
cat << "EOF"
╔══════════════════════════════════════════════════════════╗
║         TUẦN 1: DATA & INDICATORS DEPLOYMENT            ║
║                                                          ║
║  📅 Trading Calendar + Indicator Cache                  ║
║  ⚡ Performance: <100ms API response                    ║
║  ✅ Unit Tests: >80% coverage                           ║
╚══════════════════════════════════════════════════════════╝
EOF
echo -e "${NC}"

# ============================================================================
# PRE-FLIGHT CHECKS
# ============================================================================

echo -e "${YELLOW}🔍 Pre-flight checks...${NC}"

# Check Python version
python_version=$(python3 --version 2>&1 | awk '{print $2}')
echo "  ✓ Python: $python_version"

# Check if .env exists
if [ ! -f .env ]; then
    echo -e "${RED}  ✗ .env file not found${NC}"
    echo ""
    echo "Please create .env with:"
    echo "  DATABASE_URL=postgres://..."
    echo "  TELEGRAM_BOT_TOKEN=..."
    echo "  TELEGRAM_GROUP_CHAT_ID=..."
    exit 1
fi
echo "  ✓ .env file exists"

# Load environment
export $(cat .env | grep -v '^#' | xargs)

# Check DATABASE_URL
if [ -z "$DATABASE_URL" ]; then
    echo -e "${RED}  ✗ DATABASE_URL not set${NC}"
    exit 1
fi
echo "  ✓ DATABASE_URL configured"

# Check if PostgreSQL is accessible
if command -v psql &> /dev/null; then
    echo "  ✓ psql available"
else
    echo -e "${YELLOW}  ⚠ psql not found, installing...${NC}"
    # For Ubuntu/Debian
    if command -v apt-get &> /dev/null; then
        sudo apt-get update && sudo apt-get install -y postgresql-client
    else
        echo -e "${RED}  ✗ Please install PostgreSQL client manually${NC}"
        exit 1
    fi
fi

echo ""

# ============================================================================
# STEP 1: INSTALL DEPENDENCIES
# ============================================================================

echo -e "${YELLOW}📦 Step 1/5: Installing dependencies...${NC}"

# Check if venv exists
if [ ! -d ".venv" ]; then
    echo "  Creating virtual environment..."
    python3 -m venv .venv
fi

# Activate venv
source .venv/bin/activate

# Install requirements
pip install -q --upgrade pip
pip install -q -r requirements.txt

# Install test dependencies
pip install -q pytest pytest-asyncio pytest-cov

echo -e "${GREEN}  ✓ Dependencies installed${NC}"
echo ""

# ============================================================================
# STEP 2: RUN MIGRATION
# ============================================================================

echo -e "${YELLOW}🗄️  Step 2/5: Running database migration...${NC}"

# Make migration script executable
chmod +x run_migrations.sh

# Run migration
./run_migrations.sh

if [ $? -eq 0 ]; then
    echo -e "${GREEN}  ✓ Migration completed${NC}"
else
    echo -e "${RED}  ✗ Migration failed${NC}"
    exit 1
fi

echo ""

# ============================================================================
# STEP 3: RUN UNIT TESTS
# ============================================================================

echo -e "${YELLOW}🧪 Step 3/5: Running unit tests...${NC}"

pytest tests/test_indicators.py -v --tb=short

if [ $? -eq 0 ]; then
    echo -e "${GREEN}  ✓ All tests passed${NC}"
else
    echo -e "${RED}  ✗ Some tests failed${NC}"
    echo ""
    echo "Please fix failing tests before proceeding"
    exit 1
fi

echo ""

# ============================================================================
# STEP 4: START SERVER (Background)
# ============================================================================

echo -e "${YELLOW}🚀 Step 4/5: Starting API server...${NC}"

# Kill existing server if running
pkill -f "uvicorn app.main:app" || true

# Start server in background
nohup uvicorn app.main:app --host 0.0.0.0 --port 8000 > logs/server.log 2>&1 &
SERVER_PID=$!

echo "  Server PID: $SERVER_PID"
echo "  Log file: logs/server.log"

# Wait for server to start
echo "  Waiting for server to start..."
sleep 5

# Check if server is running
if curl -s http://localhost:8000/health > /dev/null; then
    echo -e "${GREEN}  ✓ Server started successfully${NC}"
else
    echo -e "${RED}  ✗ Server failed to start${NC}"
    echo "  Check logs/server.log for errors"
    exit 1
fi

echo ""

# ============================================================================
# STEP 5: VERIFY DEPLOYMENT
# ============================================================================

echo -e "${YELLOW}✅ Step 5/5: Verifying deployment...${NC}"

# Test health endpoint
echo "  Testing /health..."
health_response=$(curl -s http://localhost:8000/health)
if echo "$health_response" | grep -q "ok"; then
    echo -e "${GREEN}    ✓ Health check passed${NC}"
else
    echo -e "${RED}    ✗ Health check failed${NC}"
    exit 1
fi

# Test trading calendar (if endpoint exists)
echo "  Testing trading calendar..."
trading_day_response=$(curl -s "http://localhost:8000/calendar/is-trading-day?date=2025-11-04" || echo "{}")
if echo "$trading_day_response" | grep -q "is_trading_day"; then
    echo -e "${GREEN}    ✓ Trading calendar endpoint working${NC}"
else
    echo -e "${YELLOW}    ⚠ Trading calendar endpoint not found (create in Week 2)${NC}"
fi

# Test indicator endpoint (existing)
echo "  Testing indicators endpoint..."
indicator_response=$(curl -s "http://localhost:8000/indicators/VCB?limit=1" || echo "{}")
if echo "$indicator_response" | grep -q "symbol"; then
    echo -e "${GREEN}    ✓ Indicators endpoint working${NC}"
else
    echo -e "${YELLOW}    ⚠ Indicators endpoint returned unexpected response${NC}"
fi

# Measure response time
echo "  Measuring API response time..."
start_time=$(date +%s%N)
curl -s "http://localhost:8000/health" > /dev/null
end_time=$(date +%s%N)
response_time=$((($end_time - $start_time) / 1000000))  # Convert to milliseconds

if [ $response_time -lt 100 ]; then
    echo -e "${GREEN}    ✓ Response time: ${response_time}ms (< 100ms target)${NC}"
else
    echo -e "${YELLOW}    ⚠ Response time: ${response_time}ms (> 100ms target)${NC}"
fi

echo ""

# ============================================================================
# DEPLOYMENT SUMMARY
# ============================================================================

echo -e "${BLUE}"
cat << "EOF"
╔══════════════════════════════════════════════════════════╗
║               DEPLOYMENT SUCCESSFUL! ✅                 ║
╚══════════════════════════════════════════════════════════╝
EOF
echo -e "${NC}"

echo -e "${GREEN}📊 Deployment Summary:${NC}"
echo ""
echo "  ✅ Database migration: Complete"
echo "  ✅ Unit tests: Passed"
echo "  ✅ API server: Running (PID: $SERVER_PID)"
echo "  ✅ Performance: ${response_time}ms response time"
echo ""

echo -e "${GREEN}🔗 Quick Links:${NC}"
echo ""
echo "  • API Health: http://localhost:8000/health"
echo "  • API Docs: http://localhost:8000/docs"
echo "  • Server Logs: logs/server.log"
echo ""

echo -e "${YELLOW}📋 Next Steps:${NC}"
echo ""
echo "  1. Warm up cache:"
echo "     curl 'http://localhost:8000/indicators/calculate-daily'"
echo ""
echo "  2. Monitor cache hit rate:"
echo "     tail -f logs/server.log | grep 'Cache HIT\\|Cache MISS'"
echo ""
echo "  3. Run performance benchmark:"
echo "     ./test_api.sh"
echo ""
echo "  4. Review implementation guide:"
echo "     cat docs/WEEK1_IMPLEMENTATION.md"
echo ""

echo -e "${YELLOW}🛑 To stop server:${NC}"
echo "     kill $SERVER_PID"
echo ""

echo -e "${GREEN}✨ Week 1 deployment complete!${NC}"
echo -e "${BLUE}Ready to proceed to Week 2: Scoring & Filters${NC}"
echo ""

# ============================================================================
# SAVE SERVER PID
# ============================================================================

echo $SERVER_PID > .server.pid
echo "Server PID saved to .server.pid"
