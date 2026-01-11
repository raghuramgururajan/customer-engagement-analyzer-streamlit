#!/bin/bash

# Customer Engagement Analyzer Backend Startup Script
# This script loads the .env file and starts the backend

# Load environment variables from .env file
if [ -f .env ]; then
    export $(cat .env | grep -v '^#' | xargs)
    echo "✓ Loaded environment variables from .env file"
else
    echo "❌ .env file not found!"
    exit 1
fi

# Override GOOGLE_APPLICATION_CREDENTIALS path for local development
export GOOGLE_APPLICATION_CREDENTIALS="../service-account-key.json"

# Navigate to backend directory
cd backend

# Start the FastAPI server
../venv/bin/python -m uvicorn main:app --host 0.0.0.0 --port 8000
