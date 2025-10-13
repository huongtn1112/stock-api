#!/bin/bash
# Test Memory-Optimized API

set -e

API_URL="http://localhost:8000"

echo "🧪 Testing Memory-Optimized Calculate-Daily API"
echo "================================================="
echo ""

# Check server health
echo "1️⃣ Health Check..."
if ! curl -sf "${API_URL}/health" > /dev/null; then
    echo "❌ Server is not running!"
    echo "   Start server: uvicorn app.main:app --reload --port 8000"
    exit 1
fi
echo "✅ Server is running"
echo ""

# Test with 3 symbols (small batch)
echo "2️⃣ Testing with 3 symbols (VCB, MBB, VCI)..."
RESPONSE=$(curl -s "${API_URL}/indicators/calculate-daily?symbols=VCB,MBB,VCI")
echo "$RESPONSE" | jq .

STATUS=$(echo "$RESPONSE" | jq -r '.status')
if [ "$STATUS" = "accepted" ]; then
    echo "✅ API returned 202 Accepted"
else
    echo "❌ Unexpected status: $STATUS"
    exit 1
fi
echo ""

# Wait for background task
echo "3️⃣ Waiting for background task to complete (15-20 seconds)..."
sleep 20
echo "✅ Background task should be completed"
echo "   Check Telegram for notification"
echo ""

# Query calculated indicators
echo "4️⃣ Querying calculated indicators for VCB..."
INDICATORS=$(curl -s "${API_URL}/indicators/VCB?limit=1")
echo "$INDICATORS" | jq .

COUNT=$(echo "$INDICATORS" | jq '. | length')
if [ "$COUNT" -gt 0 ]; then
    echo "✅ Found $COUNT indicator records"
else
    echo "⚠️ No indicators found (might still be calculating)"
fi
echo ""

# Test with ALL symbols (stress test)
echo "5️⃣ STRESS TEST: Calculating ALL symbols..."
echo "   This will take 500-600 seconds (8-10 minutes)"
read -p "   Continue? (y/n) " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    RESPONSE=$(curl -s "${API_URL}/indicators/calculate-daily")
    echo "$RESPONSE" | jq .
    
    STATUS=$(echo "$RESPONSE" | jq -r '.status')
    if [ "$STATUS" = "accepted" ]; then
        echo "✅ Stress test started"
        echo "   Check server logs: tail -f logs/app.log"
        echo "   Monitor memory: watch -n 1 'ps aux | grep uvicorn'"
        echo "   Check Telegram for completion (in 8-10 minutes)"
    else
        echo "❌ Failed to start stress test"
    fi
else
    echo "⏭️ Skipped stress test"
fi
echo ""

echo "🎉 Test Complete!"
echo ""
echo "📊 Expected Results:"
echo "   - API response: < 100ms"
echo "   - Background task: 5s per symbol"
echo "   - Memory usage: < 300 MB peak"
echo "   - No worker timeout errors"
echo ""
echo "📱 Check Telegram for notifications"
echo "📈 Check server logs for memory usage"
