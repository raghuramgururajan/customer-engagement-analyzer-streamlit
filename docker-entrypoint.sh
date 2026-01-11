#!/bin/bash

# Docker entrypoint script for Customer Engagement Analyzer
# This script ensures all dependencies are properly configured

set -e

echo "🚀 Starting Customer Engagement Analyzer..."

# Create necessary directories
mkdir -p /app/uploads /app/outputs /app/local_storage

# Set proper permissions
chmod -R 755 /app/uploads /app/outputs /app/local_storage

# Verify ffmpeg installation
echo "🔍 Verifying ffmpeg installation..."
ffmpeg -version || {
    echo "❌ ffmpeg not found or not working"
    exit 1
}

# Verify ffprobe installation
echo "🔍 Verifying ffprobe installation..."
ffprobe -version || {
    echo "❌ ffprobe not found or not working"
    exit 1
}

# Set environment variables for audio processing
export FFMPEG_BINARY=ffmpeg
export FFPROBE_BINARY=ffprobe

# Start the application using supervisor
echo "✅ All dependencies verified, starting application..."
exec /usr/bin/supervisord -c /etc/supervisor/conf.d/supervisord.conf






