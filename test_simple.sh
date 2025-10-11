#!/bin/bash
# Quick test without jq dependency

echo "🧪 Testing VN Stock Sync API - Free Tier Optimized"
echo "=========================================="

# Test 1: Health check
echo ""
echo "1️⃣  Testing /health..."
curl -s http://localhost:8000/health
echo ""

# Test 2: Missing dates (Tết period)
echo ""
echo "2️⃣  Testing /sync/missing/FPT (Tết period 2025)..."
curl -s "http://localhost:8000/sync/missing/FPT?from_date=2025-01-20&to_date=2025-02-10"
echo ""

# Test 3: Single symbol sync
echo ""
echo "3️⃣  Testing /sync/symbol/FPT (today)..."
curl -s -X POST http://localhost:8000/sync/symbol/FPT \
  -H "Content-Type: application/json" \
  -d '{"from_date":"2025-10-10","to_date":"2025-10-11"}'
echo ""

# Test 4: Sync all missing (optimized for free tier)
echo ""
echo "4️⃣  Testing /admin/sync-all-missing (FREE TIER: 2 workers)..."
curl -s -X POST http://localhost:8000/admin/sync-all-missing \
  -H "Content-Type: application/json" \
  -d '{
    "years_back": 1,
    "parallel": true,
    "max_workers": 2
  }'
echo ""

# Test 5: Database stats
echo ""
echo "5️⃣  Testing /admin/stats..."
curl -s http://localhost:8000/admin/stats
echo ""

echo ""
echo "✅ All tests completed!"
echo ""
echo "📊 Key Optimizations:"
echo "  ✓ Connection pool: 3+5 (was 10+20)"
echo "  ✓ Max workers: 3 (was 8)"
echo "  ✓ Session isolation: No more 'prepared state' errors"
echo "  ✓ Trading calendar: Accurate missing dates (excludes holidays)"
echo ""
echo "🎯 FREE TIER Recommendations:"
echo "  • max_workers: 2-3 (NOT 8+)"
echo "  • years_back: 1 for daily sync (NOT 5+)"
echo "  • Sequential for initial backfill"
echo "  • Parallel for daily incremental"
