# Quick Start Guide

This guide will help you get the Customer Engagement Analyzer up and running in minutes.

## Prerequisites

- Docker and Docker Compose installed
- Google Cloud Platform account (for storage and transcription)
- OpenAI API key

## Step-by-Step Setup

### 1. Configure Environment Variables

```bash
# Copy the example environment file
cp .env .env

# Edit the .env file with your credentials
nano .env  # or use your preferred editor
```

**Minimum required variables:**
```env
OPENAI_API_KEY=sk-your-openai-key-here
SECRET_KEY=generate-a-random-secret-key-here
GOOGLE_CLOUD_PROJECT=your-gcp-project-id
GCS_BUCKET_NAME=your-gcs-bucket-name
```

**To generate a secret key:**
```bash
python3 -c "import secrets; print(secrets.token_urlsafe(32))"
```

### 2. Set Up Google Cloud

1. Go to [Google Cloud Console](https://console.cloud.google.com)
2. Create a new project or select an existing one
3. Enable these APIs:
   - Cloud Speech-to-Text API
   - Cloud Storage API
   - Cloud Firestore API
4. Create a service account:
   - Go to IAM & Admin > Service Accounts
   - Click "Create Service Account"
   - Grant these roles:
     - Cloud Storage Admin
     - Cloud Speech-to-Text Admin
     - Cloud Datastore User
5. Create and download a key:
   - Click on the service account
   - Go to "Keys" tab
   - Click "Add Key" > "Create new key"
   - Choose JSON format
   - Save as `service-account-key.json` in the project root

6. Create a Cloud Storage bucket:
   ```bash
   gsutil mb gs://your-bucket-name
   ```

### 3. Run with Docker Compose

```bash
# Build and start the application
docker-compose up --build

# Or run in detached mode
docker-compose up -d --build
```

### 4. Access the Application

Open your browser and navigate to:
- **Streamlit UI**: http://localhost:8501
- **FastAPI Docs**: http://localhost:8000/docs

### 5. Create Your First Account

1. Click "Register" on the login page
2. Fill in your details:
   - Username (3+ characters)
   - Email address
   - Password (8+ characters)
3. Click "Register"
4. Login with your credentials

### 6. Upload Your First Audio File

1. Navigate to "Upload Audio" page
2. Choose one of three methods:
   - **File Upload**: Drag and drop an audio file
   - **URL Upload**: Enter a URL to an audio file
   - **Text Upload**: Paste a conversation transcript
3. Click "Upload and Analyze"
4. Wait for the analysis to complete
5. View results in "My Analyses"

## Troubleshooting

### Cannot connect to backend
- Check if both services are running: `docker-compose ps`
- View logs: `docker-compose logs -f`

### Google Cloud authentication errors
- Verify `service-account-key.json` exists in project root
- Check that the service account has correct permissions
- Ensure the bucket exists and is accessible

### Audio upload fails
- Check file format (MP3, WAV, M4A, FLAC, OGG, AAC)
- Verify file size is under 100MB
- Check GCS bucket permissions

## Stopping the Application

```bash
# Stop services
docker-compose down

# Stop and remove volumes
docker-compose down -v
```

## Alternative: Local Development

If you prefer to run without Docker:

```bash
# Install dependencies
pip install -r requirements.txt

# Run the start script
./start.sh
```

## Next Steps

- Read the full [README.md](README.md) for detailed documentation
- Explore the API at http://localhost:8000/docs
- Customize the UI in `streamlit_app/config.py`
- Add custom analysis logic in `backend/agents/`

## Getting Help

- Check logs: `docker-compose logs -f`
- View health status: http://localhost:8000/health
- Debug info: http://localhost:8000/debug (if DEBUG=true)

## Common Configuration Options

### Change Ports

Edit `docker-compose.yml`:
```yaml
ports:
  - "8080:8501"  # Change Streamlit port to 8080
```

### Use Different OpenAI Model

Edit `.env`:
```env
OPENAI_MODEL=gpt-3.5-turbo  # or gpt-4-turbo
```

### Enable Debug Mode

Edit `.env`:
```env
DEBUG=true
```

### Add Deepgram for Better Transcription

Edit `.env`:
```env
DEEPGRAM_API_KEY=your-deepgram-api-key
```

## Production Deployment

For production deployment to Google Cloud Run or other platforms, see the [README.md](README.md) deployment section.
