"""
Pydantic models for API request and response schemas.
"""

from datetime import datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
from enum import Enum


class AnalysisStatus(str, Enum):
    """Analysis status enumeration."""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class ActionableInsight(BaseModel):
    """Model for actionable insights."""
    action: str = Field(..., description="Specific action to be taken")
    assigned_to: str = Field(..., description="Individual or team responsible")
    timeline: str = Field(..., description="Timeframe or deadline")


class SpeakerSegment(BaseModel):
    """Model for speaker diarization segment."""
    speaker: int = Field(..., description="Speaker identifier")
    start: float = Field(..., description="Start time in seconds")
    end: float = Field(..., description="End time in seconds")
    text: str = Field(..., description="Spoken text")
    confidence: float = Field(..., description="Confidence score")


class TopicDetection(BaseModel):
    """Model for topic detection results."""
    topic: str = Field(..., description="Detected topic")
    confidence: float = Field(..., description="Confidence score")
    text: str = Field(..., description="Relevant text")


class IntentRecognition(BaseModel):
    """Model for intent recognition results."""
    intent: str = Field(..., description="Detected intent")
    confidence: float = Field(..., description="Confidence score")
    text: str = Field(..., description="Relevant text")


class EntityDetection(BaseModel):
    """Model for entity detection results."""
    entity: str = Field(..., description="Detected entity")
    type: str = Field(..., description="Entity type")
    confidence: float = Field(..., description="Confidence score")
    text: str = Field(..., description="Relevant text")


class SentimentAnalysis(BaseModel):
    """Model for sentiment analysis results."""
    overall: str = Field(..., description="Overall sentiment")
    confidence: float = Field(..., description="Confidence score")
    breakdown: Optional[Dict[str, Any]] = Field(None, description="Detailed sentiment breakdown")


class ParagraphSegment(BaseModel):
    """Model for paragraph detection results."""
    text: str = Field(..., description="Paragraph text")
    start: float = Field(..., description="Start time in seconds")
    end: float = Field(..., description="End time in seconds")
    speaker: int = Field(..., description="Speaker identifier")


class DeepgramAnalysis(BaseModel):
    """Model for Deepgram intelligent analysis results."""
    transcript: str = Field(..., description="Full transcript")
    speakers: List[SpeakerSegment] = Field(..., description="Speaker diarization segments")
    summary: Optional[Dict[str, Any]] = Field(None, description="Conversation summary")
    topics: List[TopicDetection] = Field(..., description="Detected topics")
    intents: List[IntentRecognition] = Field(..., description="Detected intents")
    entities: List[EntityDetection] = Field(..., description="Detected entities")
    sentiment: Optional[SentimentAnalysis] = Field(None, description="Sentiment analysis")
    paragraphs: List[ParagraphSegment] = Field(..., description="Paragraph segments")
    monologue_analysis: Optional[Dict[str, Any]] = Field(None, description="Monologue detection analysis")
    metadata: Dict[str, Any] = Field(..., description="Analysis metadata")


class SalesAnalysisResult(BaseModel):
    """Model for sales conversation analysis results."""
    sentiment_analysis: str = Field(..., description="Customer sentiment analysis")
    key_phrases: List[str] = Field(..., description="Key phrases from the conversation")
    customer_pain_points: List[str] = Field(..., description="Customer pain points identified")
    agent_effectiveness_score: str = Field(..., description="Agent performance score")
    sales_opportunities: List[str] = Field(..., description="Sales opportunities identified")
    competitor_mentions: str = Field(..., description="Competitor mentions and context")
    call_engagement: str = Field(..., description="Customer engagement level")
    recommendations: str = Field(..., description="Strategic recommendations")
    actionable_insights: List[ActionableInsight] = Field(..., description="Actionable insights")
    deepgram_analysis: Optional[DeepgramAnalysis] = Field(None, description="Deepgram intelligent analysis")


class AudioUploadRequest(BaseModel):
    """Request model for audio upload."""
    url: Optional[str] = Field(None, description="URL to audio/video file")
    filename: Optional[str] = Field(None, description="Custom filename for URL uploads")


class AudioUploadResponse(BaseModel):
    """Response model for audio upload."""
    analysis_id: str = Field(..., description="Unique analysis identifier")
    filename: str = Field(..., description="Original filename")
    file_size: int = Field(..., description="File size in bytes")
    status: AnalysisStatus = Field(..., description="Analysis status")
    created_at: datetime = Field(..., description="Creation timestamp")
    message: str = Field(..., description="Response message")
    source: str = Field(default="file", description="Source type: 'file' or 'url'")


class AnalysisResponse(BaseModel):
    """Response model for analysis results."""
    analysis_id: str = Field(..., description="Unique analysis identifier")
    filename: str = Field(..., description="Original filename")
    custom_filename: Optional[str] = Field(None, description="Custom filename provided by user")
    status: AnalysisStatus = Field(..., description="Analysis status")
    created_at: datetime = Field(..., description="Creation timestamp")
    completed_at: Optional[datetime] = Field(None, description="Completion timestamp")
    transcript: Optional[str] = Field(None, description="Audio transcript")
    analysis_results: Optional[SalesAnalysisResult] = Field(None, description="Analysis results")
    error_message: Optional[str] = Field(None, description="Error message if failed")


class AnalysisListResponse(BaseModel):
    """Response model for listing analyses."""
    analyses: List[AnalysisResponse] = Field(..., description="List of analyses")
    total: int = Field(..., description="Total number of analyses")


class HealthResponse(BaseModel):
    """Health check response model."""
    status: str = Field(..., description="Service status")
    timestamp: datetime = Field(..., description="Current timestamp")
    version: str = Field(..., description="API version")


class ErrorResponse(BaseModel):
    """Error response model."""
    error: str = Field(..., description="Error message")
    detail: Optional[str] = Field(None, description="Detailed error information")
    timestamp: datetime = Field(..., description="Error timestamp")


class SignedUrlRequest(BaseModel):
    """Request model for generating signed URLs for direct GCS upload."""
    filename: str = Field(..., description="Original filename")
    file_size: int = Field(..., description="File size in bytes")
    content_type: str = Field(..., description="MIME type of the file")
    custom_filename: Optional[str] = Field(None, description="Custom filename for the analysis")


class SignedUrlResponse(BaseModel):
    """Response model for signed URL generation."""
    analysis_id: str = Field(..., description="Unique analysis identifier")
    upload_url: str = Field(..., description="Signed URL for direct upload to GCS")
    gcs_path: str = Field(..., description="GCS path where file will be stored")
    expires_at: datetime = Field(..., description="URL expiration time")
    message: str = Field(..., description="Success message")

