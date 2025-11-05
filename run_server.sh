#!/bin/bash
# Script để chạy server local

echo "Starting VN Stock Sync API..."
echo "Server will run on http://localhost:8000"
echo "Press Ctrl+C to stop"
echo ""

cd /home/huongtn/git/stock-api

# Try different venv locations
if [ -f "/home/huongtn/git/stock-trace/stock-api/.venv/bin/uvicorn" ]; then
    /home/huongtn/git/stock-trace/stock-api/.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
elif [ -f "/home/huongtn/git/stock-api/.venv/bin/uvicorn" ]; then
    /home/huongtn/git/stock-api/.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
else
    # Fallback to system python
    echo "Using system uvicorn..."
    uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
fi
