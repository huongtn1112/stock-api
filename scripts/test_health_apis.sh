#!/bin/bash
#
# 🧪 Test Database Health APIs
# ============================
#
# Script để test các health check APIs
#

set -e

API_URL="${API_URL:-http://localhost:8000}"

echo "🧪 Testing Database Health APIs"
echo "================================"
echo ""
echo "API URL: $API_URL"
echo ""

# Test 1: Basic health
echo "Test 1: Basic Health Check"
echo "GET /health"
echo "---"
curl -s "$API_URL/health" | python -m json.tool || echo "❌ Failed"
echo ""
echo ""

# Test 2: Database health (quick)
echo "Test 2: Database Health Check (Quick)"
echo "GET /health/database"
echo "---"
curl -s "$API_URL/health/database" | python -m json.tool || echo "❌ Failed"
echo ""
echo ""

# Test 3: Database health (detailed)
echo "Test 3: Database Health Check (Detailed)"
echo "GET /health/database?detailed=true"
echo "---"
curl -s "$API_URL/health/database?detailed=true" | python -m json.tool || echo "❌ Failed"
echo ""
echo ""

# Test 4: Full detailed health
echo "Test 4: Detailed Health Check"
echo "GET /health/detailed"
echo "---"
curl -s "$API_URL/health/detailed" | python -m json.tool || echo "❌ Failed"
echo ""
echo ""

# Test 5: Admin stats
echo "Test 5: Database Stats"
echo "GET /admin/stats"
echo "---"
curl -s "$API_URL/admin/stats" | python -m json.tool || echo "❌ Failed"
echo ""
echo ""

echo "✅ All tests completed!"
echo ""
echo "💡 Tips:"
echo "  - Check health before running sync"
echo "  - Monitor database size regularly (1GB limit for free tier)"
echo "  - Run sync if missing_data status is warning/critical"
