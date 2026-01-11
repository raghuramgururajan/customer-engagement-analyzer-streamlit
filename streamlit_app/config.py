"""
Streamlit application configuration.
"""

import os
from typing import List

# API Configuration
API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000")

# File Upload Configuration
ALLOWED_AUDIO_FORMATS = [".mp3", ".wav", ".m4a", ".flac", ".ogg", ".aac"]
ALLOWED_TEXT_FORMATS = [".txt", ".md", ".csv", ".pdf"]
MAX_FILE_SIZE_MB = 20  # Maximum audio file size in MB
MAX_TEXT_FILE_SIZE_MB = 10  # Maximum text/context file size in MB

# UI Configuration
APP_TITLE = "Customer Engagement Analyzer"
APP_ICON = "🎙️"
PAGE_LAYOUT = "wide"
INITIAL_SIDEBAR_STATE = "expanded"

# Session State Keys
SESSION_TOKEN = "auth_token"
SESSION_USER = "user"
SESSION_ANALYSES = "analyses"
SESSION_SELECTED_ANALYSIS = "selected_analysis"

# Colors
PRIMARY_COLOR = "#2563eb"
SUCCESS_COLOR = "#10b981"
ERROR_COLOR = "#ef4444"
WARNING_COLOR = "#f59e0b"
