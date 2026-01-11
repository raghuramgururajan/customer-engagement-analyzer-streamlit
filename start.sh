#!/bin/bash

# Start script for local development
# This script starts both FastAPI and Streamlit

set -euo pipefail

echo "Starting Customer Engagement Analyzer..."

# Resolve project root regardless of where this script is invoked from
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_ROOT="$SCRIPT_DIR"
cd "$PROJECT_ROOT"

# Use virtual environment python by default, allow override via $PYTHON
if [ -f "$PROJECT_ROOT/venv/bin/python" ]; then
    PYTHON="$PROJECT_ROOT/venv/bin/python"
else
    PYTHON=${PYTHON:-python3}
fi

# Check if .env file exists
if [ ! -f "$PROJECT_ROOT/.env" ]; then
    echo "Error: .env file not found. Please copy .env.example to .env and configure it."
    exit 1
fi

# Load environment variables safely
set -a
source "$PROJECT_ROOT/.env"
set +a

# Check if service account key exists
if [ ! -f "$PROJECT_ROOT/service-account-key.json" ]; then
    echo "Warning: service-account-key.json not found. Google Cloud features may not work."
fi

# Start FastAPI in background
echo "Starting FastAPI backend on port 8000..."
(
    cd "$PROJECT_ROOT/backend"
    # Ensure environment variables are available
    export $(cat "$PROJECT_ROOT/.env" | grep -v '^#' | xargs)
    exec "$PYTHON" -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
) &
FASTAPI_PID=$!

# Wait briefly and report if uvicorn failed immediately
sleep 2 || true
if ! kill -0 "$FASTAPI_PID" >/dev/null 2>&1; then
    echo "Error: Failed to start FastAPI (uvicorn). Ensure $PYTHON and uvicorn are installed."
    echo "Try: $PYTHON -m pip install -r requirements.txt"
    exit 1
fi

# Start Streamlit
echo "Starting Streamlit frontend on port 8501..."
"$PYTHON" -m streamlit run "$PROJECT_ROOT/app.py" --server.port=8501 --server.address=0.0.0.0 &
STREAMLIT_PID=$!

echo ""
echo "✅ Application started successfully!"
echo ""
echo "FastAPI:   http://localhost:8000"
echo "Streamlit: http://localhost:8501"
echo "API Docs:  http://localhost:8000/docs"
echo ""
echo "Press Ctrl+C to stop both services"
echo ""

# Ensure both processes are terminated on Ctrl+C
trap "kill $FASTAPI_PID $STREAMLIT_PID 2>/dev/null || true; exit" INT TERM

# Wait for either process to exit, then clean up the other
wait $FASTAPI_PID $STREAMLIT_PID || true
kill $FASTAPI_PID $STREAMLIT_PID 2>/dev/null || true
