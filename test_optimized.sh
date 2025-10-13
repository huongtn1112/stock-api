#!/bin/bash
# Quick test script for optimized API

echo "🧪 Testing VN Stock Sync API - Free Tier Optimized"
echo "=" 60

# Test 1: Health check
echo ""
echo "1️⃣  Testing /health..."
curl -s http://localhost:8000/health | jq .

# Test 2: Missing dates check (includes holiday validation)
echo ""
echo "2️⃣  Testing /sync/missing/FPT (Tết period)..."
curl -s "http://localhost:8000/sync/missing/FPT?from_date=2025-01-20&to_date=2025-02-10" | jq '{
  symbol,
  total_trading_days,
  existing_count,
  missing_count,
  note
}'

# Test 3: Single symbol sync
echo ""
echo "3️⃣  Testing /sync/symbol/FPT (single day)..."
curl -s -X POST http://localhost:8000/sync/symbol/FPT \
  -H "Content-Type: application/json" \
  -d '{"from_date":"2025-10-10","to_date":"2025-10-11"}' | jq '{
  symbol,
  status,
  missing_count,
  inserted
}'

# Test 4: Sync all missing (limited workers for free tier)
echo ""
echo "4️⃣  Testing /admin/sync-all-missing (FREE TIER mode)..."
curl -s -X POST http://localhost:8000/admin/sync-all-missing \
  -H "Content-Type: application/json" \
  -d '{
    "years_back": 1,
    "parallel": true,
    "max_workers": 2
  }' | jq '{
  status,
  summary: {
    total_symbols: .summary.total_symbols,
    success: .summary.success,
    errors: .summary.errors,
    up_to_date: .summary.up_to_date,
    total_records_inserted: .summary.total_records_inserted,
    optimization: .summary.optimization
  }
}'

# Test 5: Database stats
echo ""
echo "5️⃣  Testing /admin/stats..."
curl -s http://localhost:8000/admin/stats | jq '{
  config,
  stock_data,
  top_3_symbols: .top_symbols_by_coverage[0:3]
}'

echo ""
echo "✅ All tests completed!"
echo ""
echo "📊 Key Optimizations Applied:"
echo "  • Connection pool: 3+5 (was 10+20)"
echo "  • Max workers: 3 (was 8)"
echo "  • Session isolation: Each worker gets own session"
echo "  • Trading calendar: Excludes weekends + Vietnam holidays"
echo ""
echo "🎯 Recommended for FREE TIER:"
echo "  • Use max_workers: 2-3 (not 8+)"
echo "  • Sequential mode for initial backfill"
echo "  • Parallel mode for daily incremental sync"
