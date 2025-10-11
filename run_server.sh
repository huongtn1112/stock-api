#!/bin/bash
# Script để chạy server local

echo "Starting VN Stock Sync API..."
echo "Server will run on http://localhost:8000"
echo "Press Ctrl+C to stop"
echo ""

cd /home/huongtn/git/stock-api
/home/huongtn/git/stock-api/.venv/bin/python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
