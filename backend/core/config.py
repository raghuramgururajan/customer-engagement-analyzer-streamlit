"""
Core configuration settings for the Customer Engagement Analyzer application.
"""

import os
from typing import List, Optional, Union
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field, field_validator


class Settings(BaseSettings):
    """Application settings."""
    model_config = SettingsConfigDict(
        env_file=".env",
        case_sensitive=False,
        extra="ignore"
    )
    
    # API Configuration
    app_name: str = "Customer Engagement Analyzer API"
    app_version: str = "1.0.0"
    debug: bool = Field(default=False, env="DEBUG")
    
    # CORS Configuration
    cors_origins: Union[List[str], str] = Field(
        default=[
            "http://localhost:3000",
            "http://localhost:3001",
            "http://localhost:5173",
            "http://localhost:8501",
            "https://customer-engagement-frontend-985992315179.us-central1.run.app"
        ],
        env="CORS_ORIGINS"
    )
    
    @field_validator('cors_origins', mode='before')
    @classmethod
    def parse_cors_origins(cls, v):
        """Parse CORS origins from comma-separated string or list."""
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(',') if origin.strip()]
        return v
    
    # OpenAI Configuration
    openai_api_key: str = Field(..., env="OPENAI_API_KEY")
    openai_model: str = Field(default="gpt-4", env="OPENAI_MODEL")
    temperature: float = Field(default=0.7, env="TEMPERATURE")
    
    # Google Cloud Configuration
    google_application_credentials: Optional[str] = Field(
        default=None, env="GOOGLE_APPLICATION_CREDENTIALS"
    )
    google_cloud_project: Optional[str] = Field(default=None, env="GOOGLE_CLOUD_PROJECT")
    gcs_bucket_name: Optional[str] = Field(default=None, env="GCS_BUCKET_NAME")
    gcs_url_expiry_minutes: int = Field(default=60, env="GCS_URL_EXPIRY_MINUTES")
    
    # Development Configuration
    local_development: bool = Field(default=True, env="LOCAL_DEVELOPMENT")
    # Database Configuration
    database_url: Optional[str] = Field(default=None, env="DATABASE_URL")
    
    # File Upload Configuration
    max_file_size: int = Field(default=100 * 1024 * 1024, env="MAX_FILE_SIZE")  # 100MB
    allowed_audio_extensions: str = Field(
        default=".mp3,.wav,.m4a,.flac,.ogg,.aac",
        env="ALLOWED_AUDIO_EXTENSIONS"
    )
    
    @property
    def allowed_audio_extensions_list(self) -> List[str]:
        """Get allowed audio extensions as a list."""
        return [ext.strip() for ext in self.allowed_audio_extensions.split(',') if ext.strip()]
    
    # Storage Paths
    upload_dir: str = Field(default="uploads", env="UPLOAD_DIR")
    output_dir: str = Field(default="outputs", env="OUTPUT_DIR")
    local_storage_dir: str = Field(default="local_storage", env="LOCAL_STORAGE_DIR")
    
    # Authentication settings
    secret_key: str = Field(default="your-secret-key-change-this-in-production", env="SECRET_KEY")
    access_token_expire_minutes: int = Field(default=30, env="ACCESS_TOKEN_EXPIRE_MINUTES")
    
    # Multi-tenant settings
    gcs_user_data_prefix: str = Field(default="user-data", env="GCS_USER_DATA_PREFIX")
    
    # Deepgram Configuration
    deepgram_api_key: Optional[str] = Field(default=None, env="DEEPGRAM_API_KEY")
    deepgram_model: str = Field(default="nova-3", env="DEEPGRAM_MODEL")
    deepgram_language: str = Field(default="en", env="DEEPGRAM_LANGUAGE")
    
    # Anthropic Claude Configuration
    anthropic_api_key: Optional[str] = Field(default=None, env="ANTHROPIC_API_KEY")
    
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # Ensure directories exist
        os.makedirs(self.upload_dir, exist_ok=True)
        os.makedirs(self.output_dir, exist_ok=True)
        os.makedirs(self.local_storage_dir, exist_ok=True)
        # Auto-enable debug in local development for clearer error messages
        if self.local_development and not self.debug:
            self.debug = True


# Global settings instance
settings = Settings()

