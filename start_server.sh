#!/bin/bash
# Production server startup script for VN Stock Sync API

# Kill existing server processes
echo "� Stopping existing server processes..."
pkill -f 'uvicorn app.main:app' 2>/dev/null || true
sleep 2

# Check if virtual environment exists
if [ ! -d ".venv" ]; then
    echo "❌ Virtual environment not found. Please run setup first."
    exit 1
fi

# Activate virtual environment
source .venv/bin/activate

# Set environment variables
export PYTHONPATH="${PYTHONPATH}:$(pwd)"

# Start server with nohup for persistent background operation
echo "📡 Starting server on http://0.0.0.0:8000"
echo "📝 Logs will be written to server.log"
echo "🛑 To stop server: pkill -f 'uvicorn app.main:app'"

nohup python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 > server.log 2>&1 &

# Wait a moment for server to start
sleep 2

# Check if server is running
if curl -s http://localhost:8000/health > /dev/null; then
    echo "✅ Server started successfully!"
    echo "🌐 API Documentation: http://localhost:8000/docs"
    echo "💚 Health Check: http://localhost:8000/health"
else
    echo "❌ Server failed to start. Check server.log for details."
    exit 1
fi

echo "🎯 Server is running in background. Use 'tail -f server.log' to monitor logs."