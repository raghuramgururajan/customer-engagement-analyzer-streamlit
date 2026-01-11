# Customer Engagement Analyzer - Streamlit Edition

A comprehensive customer engagement analysis application that processes audio files to provide detailed insights on customer interactions using AI-powered analysis. This version features a **Streamlit frontend** for simplified deployment and a clean, modern user interface.

## Features

### Audio Analysis
- **Multiple Upload Methods**: Upload audio files directly, from URLs, or paste text transcriptions
- **Supported Formats**: MP3, WAV, M4A, FLAC, OGG, AAC
- **Context Files**: Optional text context files (TXT, MD, CSV, PDF) for enhanced analysis

### AI-Powered Insights
- **Sentiment Analysis**: Evaluate customer tone and mood throughout the conversation
- **Key Phrases Extraction**: Identify critical phrases indicating interests, concerns, or objections
- **Pain Points Identification**: Detect specific customer issues and obstacles
- **Agent Effectiveness Scoring**: Performance evaluation on a scale of 1-10
- **Sales Opportunities**: Highlight upselling and cross-selling opportunities
- **Competitor Mentions**: Track references to competitors
- **Call Engagement Analysis**: Measure customer engagement levels
- **Actionable Recommendations**: Tailored advice for improving future interactions

### User Management
- **Authentication**: Secure user registration and login
- **Analysis History**: Track all your analyses with status indicators
- **Statistics Dashboard**: View your usage statistics and trends
- **Data Visualization**: Interactive charts and graphs

## Technology Stack

### Frontend
- **Streamlit**: Modern Python web framework for data applications
- **Plotly**: Interactive data visualizations

### Backend
- **FastAPI**: High-performance async API framework
- **LangGraph**: Advanced agent orchestration for AI workflows
- **OpenAI GPT**: Large language model for analysis
- **Deepgram**: Advanced speech-to-text with speaker diarization
- **Google Cloud Speech-to-Text**: Alternative transcription service
- **Anthropic Claude**: Content moderation

### Storage & Database
- **Google Cloud Storage**: Audio file storage
- **Google Firestore**: User and analysis data

### Deployment
- **Docker**: Containerized deployment
- **Supervisor**: Process management for FastAPI and Streamlit

## Prerequisites

- Docker and Docker Compose
- Google Cloud Platform account with the following APIs enabled:
  - Cloud Speech-to-Text API
  - Cloud Storage API
  - Cloud Firestore API
- OpenAI API key
- Deepgram API key (optional)
- Anthropic API key (optional, for content moderation)

## Quick Start

### 1. Clone the Repository

```bash
git clone <repository-url>
cd customer-engagement-analyzer-streamlit
```

### 2. Configure Environment Variables

Copy the example environment file and fill in your credentials:

```bash
cp .env .env
```

Edit `.env` with your API keys and configuration:

```env
OPENAI_API_KEY=your_openai_api_key_here
DEEPGRAM_API_KEY=your_deepgram_api_key_here
ANTHROPIC_API_KEY=your_anthropic_api_key_here
SECRET_KEY=your_secret_key_here
GOOGLE_CLOUD_PROJECT=your_gcp_project_id
GCS_BUCKET_NAME=your_gcs_bucket_name
```

### 3. Set Up Google Cloud Credentials

1. Create a service account in Google Cloud Console
2. Download the service account key as `service-account-key.json`
3. Place it in the project root directory
4. Ensure the service account has the following permissions:
   - Cloud Storage Admin
   - Cloud Speech-to-Text Admin
   - Cloud Datastore User

### 4. Run with Docker Compose

```bash
docker-compose up --build
```

### 5. Access the Application

- **Streamlit UI**: http://localhost:8501
- **FastAPI Docs**: http://localhost:8000/docs
- **Health Check**: http://localhost:8000/health

## Project Structure

```
customer-engagement-analyzer-streamlit/
├── app.py                          # Main Streamlit application
├── backend/                        # FastAPI backend (preserved from original)
│   ├── agents/                     # LangGraph agents
│   │   └── sales_analysis_agent.py
│   ├── api/                        # API endpoints
│   │   └── endpoints/
│   │       ├── firestore_auth.py
│   │       └── firestore_audio_analysis.py
│   ├── core/                       # Core configuration
│   │   ├── config.py
│   │   ├── firestore_db.py
│   │   └── security.py
│   ├── models/                     # Data models
│   │   ├── schemas.py
│   │   └── firestore_analysis.py
│   ├── services/                   # Service layer
│   │   ├── audio_service.py
│   │   ├── transcription_service.py
│   │   ├── storage_service.py
│   │   └── content_moderation_service.py
│   └── main.py                     # FastAPI application
├── streamlit_app/                  # Streamlit frontend
│   ├── components/                 # Reusable UI components
│   │   ├── auth.py                # Authentication components
│   │   ├── upload.py              # Upload components
│   │   ├── results.py             # Results display components
│   │   └── charts.py              # Chart components
│   ├── utils/                      # Utility functions
│   │   ├── api_client.py          # API client for backend
│   │   ├── session.py             # Session management
│   │   └── validators.py          # Input validators
│   └── config.py                   # Streamlit configuration
├── Dockerfile                      # Docker configuration
├── docker-compose.yml              # Docker Compose configuration
├── supervisord.conf                # Supervisor process manager config
├── requirements.txt                # Python dependencies
├── .env.example                    # Environment variables template
└── README.md                       # This file
```

## Usage Guide

### Registration and Login

1. Open the application at http://localhost:8501
2. Click "Register" to create a new account
3. Fill in your username, email, and password
4. Login with your credentials

### Uploading Audio for Analysis

The application supports three upload methods:

#### 1. File Upload
1. Navigate to the "Upload Audio" page
2. Click on the "File Upload" tab
3. Drag and drop an audio file or click to browse
4. Optionally add a custom filename and context file
5. Click "Upload and Analyze"

#### 2. URL Upload
1. Navigate to the "Upload Audio" page
2. Click on the "URL Upload" tab
3. Enter the URL of an audio file
4. Optionally add a custom filename and context text
5. Click "Upload and Analyze"

#### 3. Text Upload
1. Navigate to the "Upload Audio" page
2. Click on the "Text Upload" tab
3. Paste the conversation transcript
4. Optionally add a custom filename and context text
5. Click "Analyze Text"

### Viewing Analysis Results

1. Navigate to "My Analyses" page
2. View your statistics dashboard
3. Browse your analysis history
4. Click "View" on any completed analysis
5. Explore comprehensive insights including:
   - Sentiment analysis
   - Key phrases
   - Customer pain points
   - Agent effectiveness score
   - Sales opportunities
   - Competitor mentions
   - Call engagement metrics
   - Actionable recommendations

## API Endpoints

The FastAPI backend provides the following endpoints:

### Authentication
- `POST /api/auth/register` - Register a new user
- `POST /api/auth/login` - Login and get access token
- `GET /api/auth/me` - Get current user information

### Analysis
- `POST /api/get-upload-url` - Get signed URL for GCS upload
- `POST /api/upload-audio` - Process uploaded audio file
- `POST /api/upload-from-url` - Upload audio from URL
- `POST /api/upload-from-text` - Upload text transcription
- `GET /api/analyses` - List user's analyses
- `GET /api/analysis/{id}` - Get specific analysis
- `DELETE /api/analysis/{id}` - Delete an analysis
- `GET /api/user-stats` - Get user statistics

### System
- `GET /health` - Health check endpoint
- `GET /debug` - Debug information (if enabled)

## Configuration

### Environment Variables

All configuration is done through environment variables. See `.env.example` for a complete list.

**Required Variables:**
- `OPENAI_API_KEY`: Your OpenAI API key
- `SECRET_KEY`: Secret key for JWT token generation
- `GOOGLE_APPLICATION_CREDENTIALS`: Path to GCS service account key
- `GOOGLE_CLOUD_PROJECT`: Your GCP project ID
- `GCS_BUCKET_NAME`: Your GCS bucket name

**Optional Variables:**
- `DEEPGRAM_API_KEY`: Deepgram API key for enhanced transcription
- `ANTHROPIC_API_KEY`: Anthropic API key for content moderation
- `DEBUG`: Enable debug mode (default: false)
- `OPENAI_MODEL`: OpenAI model to use (default: gpt-4)

### Customization

You can customize the Streamlit interface by modifying `streamlit_app/config.py`:

```python
APP_TITLE = "Customer Engagement Analyzer"
APP_ICON = "🎙️"
PAGE_LAYOUT = "wide"
PRIMARY_COLOR = "#2563eb"
```

## Deployment

### Local Development

```bash
# Run with Docker Compose
docker-compose up --build

# Or run manually
pip install -r requirements.txt
uvicorn backend.main:app --host 0.0.0.0 --port 8000 &
streamlit run app.py --server.port 8501
```

### Production Deployment

#### Docker

```bash
# Build image
docker build -t customer-engagement-analyzer .

# Run container
docker run -p 8501:8501 \
  -e OPENAI_API_KEY=your_key \
  -e SECRET_KEY=your_secret \
  -v $(pwd)/service-account-key.json:/app/service-account-key.json:ro \
  customer-engagement-analyzer
```

#### Cloud Run (Google Cloud)

```bash
# Build and push to Container Registry
gcloud builds submit --tag gcr.io/PROJECT_ID/customer-engagement-analyzer

# Deploy to Cloud Run
gcloud run deploy customer-engagement-analyzer \
  --image gcr.io/PROJECT_ID/customer-engagement-analyzer \
  --platform managed \
  --region us-central1 \
  --allow-unauthenticated \
  --set-env-vars OPENAI_API_KEY=your_key,SECRET_KEY=your_secret
```

## Troubleshooting

### Common Issues

**Issue**: Cannot connect to backend API
- **Solution**: Ensure FastAPI is running on port 8000 and `API_BASE_URL` is set correctly

**Issue**: Google Cloud authentication errors
- **Solution**: Verify `service-account-key.json` exists and has correct permissions

**Issue**: Audio upload fails
- **Solution**: Check file format and size limits, ensure GCS bucket exists

**Issue**: Analysis takes too long
- **Solution**: Large files may take several minutes to process. Check logs for progress.

### Logs

View application logs:

```bash
# Docker Compose logs
docker-compose logs -f

# Container logs
docker logs <container_id>

# Supervisor logs (inside container)
tail -f /var/log/supervisor/*.log
```

## Development

### Adding New Features

1. **Backend**: Add new endpoints in `backend/api/endpoints/`
2. **Frontend**: Create new components in `streamlit_app/components/`
3. **API Client**: Update `streamlit_app/utils/api_client.py` with new methods

### Testing

```bash
# Install dev dependencies
pip install pytest pytest-asyncio

# Run tests
pytest backend/tests/
```

## Architecture Improvements

This Streamlit version offers several advantages over the original React version:

1. **Simplified Deployment**: Single Docker container runs both frontend and backend
2. **No Build Step**: No need to compile frontend assets
3. **Python-Only**: Entire stack uses Python, reducing complexity
4. **Modular Code**: Clean separation of components, utilities, and pages
5. **Easy Customization**: Simple configuration and theming
6. **Built-in Features**: Streamlit provides authentication, caching, and state management

## License

This project is licensed under the MIT License.

## Support

For issues, questions, or contributions, please open an issue on the project repository.

## Acknowledgments

- **OpenAI** for GPT models
- **Deepgram** for speech-to-text services
- **Anthropic** for Claude models
- **Google Cloud** for infrastructure services
- **Streamlit** for the amazing web framework
- **FastAPI** for the high-performance backend framework
