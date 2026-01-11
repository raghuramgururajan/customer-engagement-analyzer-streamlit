#!/bin/bash

# Customer Engagement Analyzer Streamlit Startup Script
# This script loads the .env file and starts the Streamlit frontend

# Load environment variables from .env file
if [ -f .env ]; then
    export $(cat .env | grep -v '^#' | xargs)
    echo "✓ Loaded environment variables from .env file"
else
    echo "❌ .env file not found!"
    exit 1
fi

# Start Streamlit
./venv/bin/streamlit run app.py --server.port 8501 --server.headless true






