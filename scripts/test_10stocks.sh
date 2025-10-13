#!/bin/bash

################################################################################
# FINAL TEST - Backdate với 10 symbols top
################################################################################

set -e

echo "🧪 FINAL TEST - Backdate 10 Top Stocks"
echo "======================================="
echo ""

# Test với 10 symbols top
TEST_SYMBOLS="VCB,BID,CTG,MBB,TCB,VPB,HPG,VNM,FPT,GAS"

echo "Testing with:"
echo "  - Symbols: $TEST_SYMBOLS"
echo "  - Lookback: 7 days"
echo "  - Batch: 5 symbols"
echo ""

curl -s "http://localhost:8000/indicators/backdate?symbols=$TEST_SYMBOLS&lookback_days=7" \
    | python -m json.tool

echo ""
echo "✅ Test completed!"
