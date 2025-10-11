#!/bin/bash
# Quick Start Script for VN Stock Sync API

echo "======================================================================"
echo "  VN STOCK SYNC API - QUICK START"
echo "======================================================================"
echo ""

# Check if server is running
if ! curl -s http://localhost:8000/health > /dev/null 2>&1; then
    echo "❌ Server is not running!"
    echo "Please start the server first:"
    echo "  ./run_server.sh"
    echo ""
    exit 1
fi

echo "✅ Server is running!"
echo ""

# 1. Check stats
echo "1️⃣  Checking database stats..."
echo "---------------------------------------------------------------------"
curl -s http://localhost:8000/admin/stats | python3 -m json.tool | grep -A 20 "config"
echo ""

# 2. Test sync one symbol  
echo "2️⃣  Testing sync for one symbol (FPT - last 10 days)..."
echo "---------------------------------------------------------------------"
curl -s -X POST http://localhost:8000/sync/symbol/FPT \
  -H "Content-Type: application/json" \
  -d '{"from_date":"2024-10-01","to_date":"2024-10-10"}' \
  | python3 -m json.tool
echo ""

# 3. Check missing dates
echo "3️⃣  Checking missing dates for FPT..."
echo "---------------------------------------------------------------------"
curl -s "http://localhost:8000/sync/missing/FPT?from_date=2024-01-01&to_date=2024-12-31" \
  | python3 -m json.tool | head -15
echo ""

echo "======================================================================"
echo "✅ Quick test completed!"
echo ""
echo "📘 Next steps:"
echo "  - View full API docs: http://localhost:8000/docs"
echo "  - Sync all missing data: curl -X POST http://localhost:8000/admin/sync-all-missing -H 'Content-Type: application/json' -d '{\"parallel\":true}'"
echo "  - Read detailed guide: cat API_DOCS.md"
echo "======================================================================"
