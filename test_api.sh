#!/bin/bash
# Script kiểm thử nhanh API

echo "=== Testing VN Stock Sync API ==="
echo ""

# Test health check
echo "1. Testing /health endpoint..."
curl -s -X GET http://localhost:8000/health | jq .
echo ""

# Test root
echo "2. Testing / endpoint..."
curl -s -X GET http://localhost:8000/ | jq .
echo ""

# Test sync single symbol
echo "3. Testing /sync/symbol/FPT..."
curl -s -X POST http://localhost:8000/sync/symbol/FPT \
  -H "Content-Type: application/json" \
  -d '{"from_date":"2024-01-01","to_date":"2024-01-10"}' | jq .
echo ""

# Test missing dates
echo "4. Testing /sync/missing/FPT..."
curl -s -X GET "http://localhost:8000/sync/missing/FPT?from_date=2024-01-01&to_date=2024-01-10" | jq .
echo ""

echo "=== Tests completed ==="
