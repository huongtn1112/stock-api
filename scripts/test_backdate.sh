#!/bin/bash

################################################################################
# QUICK TEST - Backdate Script
# Tests with 5 symbols, 7 days to verify everything works
################################################################################

set -e

echo "🧪 Quick Test - Backdate Script"
echo "================================"
echo ""
echo "Testing with:"
echo "  - 5 symbols (VCB,MBB,CTG,HPG,VNM)"
echo "  - 7 days lookback"
echo "  - Batch size: 2"
echo ""

# Run test
./scripts/backdate_3years.sh \
    --auto \
    --batch 2 \
    --lookback 7 \
    --url http://localhost:8000

echo ""
echo "✅ Test completed!"
echo ""
echo "To run FULL 3-year backdate:"
echo "  ./scripts/backdate_3years.sh --auto"
echo ""
