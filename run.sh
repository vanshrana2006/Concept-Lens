#!/bin/bash

# Navigate to project root directory
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$SCRIPT_DIR"

echo "==================================================="
echo "  Starting ConceptLens Backend & Frontend"
echo "==================================================="

# ── Kill any existing process on port 8000 ──────────────────────────────────
EXISTING_PID=$(lsof -ti :8000 2>/dev/null)
if [ -n "$EXISTING_PID" ]; then
    echo "⚠️  Port 8000 already in use (PID: $EXISTING_PID). Stopping it..."
    kill -9 $EXISTING_PID 2>/dev/null
    sleep 1
    echo "✓  Port 8000 is now free."
fi

# Cleanup function to kill background backend process on script termination (Ctrl+C)
cleanup() {
    echo ""
    echo "🛑 Stopping backend server (PID: $BACKEND_PID)..."
    kill $BACKEND_PID 2>/dev/null
    exit 0
}

trap cleanup SIGINT SIGTERM

echo "📦 Starting Backend on http://127.0.0.1:8000..."
cd "$SCRIPT_DIR/backend"
python3 -m pip install -r requirements.txt --break-system-packages -q > /dev/null 2>&1
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload &
BACKEND_PID=$!

sleep 2

echo "💻 Starting Frontend on http://localhost:5173..."
cd "$SCRIPT_DIR/frontend"
npm run dev
