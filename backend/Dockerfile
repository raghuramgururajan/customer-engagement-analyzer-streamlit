FROM python:3.11-slim

WORKDIR /app

# Install system dependencies for audio processing and Cloud Run
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        build-essential \
        curl \
        ffmpeg \
        libsndfile1 \
        libsndfile1-dev \
        libasound2-dev \
        portaudio19-dev \
        python3-pip \
        pkg-config \
        && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/*

# Install yt-dlp for video platform support (latest version)
RUN pip3 install --upgrade yt-dlp

# Install Poetry
RUN curl -sSL https://install.python-poetry.org | python3 -
ENV PATH="/root/.local/bin:$PATH"

# Copy poetry configuration files
COPY pyproject.toml poetry.lock* ./

# Copy backend source code
COPY backend/ ./backend/
COPY shared/ ./shared/

# Create a dummy README.md if it doesn't exist
RUN test -f README.md || echo "# Customer Engagement Analyzer Backend" > README.md

# Create upload/output directories to avoid runtime crash
RUN mkdir -p /app/uploads /app/outputs /app/local_storage /app/shared

# Copy service account key if it exists (optional)
# Note: This will fail if the file doesn't exist, but that's handled in the deployment script
COPY service-account-key.json /app/service-account-key.json

# Configure poetry to not create a virtual environment
RUN poetry config virtualenvs.create false

# Install dependencies
RUN poetry install --no-interaction --no-ansi

# Copy entrypoint script
COPY docker-entrypoint-cloudrun.sh /usr/local/bin/
RUN chmod +x /usr/local/bin/docker-entrypoint-cloudrun.sh

# Expose port for Cloud Run
EXPOSE 8080

# Set entrypoint
ENTRYPOINT ["docker-entrypoint-cloudrun.sh"]
