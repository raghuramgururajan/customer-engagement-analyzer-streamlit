"""
Analysis model for storing conversation analysis data with user relationships.
"""

from datetime import datetime
from typing import Optional, Dict, Any
from sqlalchemy import Column, Integer, String, DateTime, Boolean, Text, ForeignKey, JSON, Index
from sqlalchemy.orm import relationship
from pydantic import BaseModel, Field

from backend.models.schemas import AnalysisStatus, SalesAnalysisResult
from backend.core.database import Base



class Analysis(Base):
    """Analysis database model with user relationship."""
    __tablename__ = "analyses"

    id = Column(Integer, primary_key=True, index=True)
    analysis_id = Column(String(36), unique=True, index=True, nullable=False)  # UUID
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    
    # File information
    filename = Column(String(255), nullable=False)
    custom_filename = Column(String(255), nullable=True)  # Custom filename for display
    file_size = Column(Integer, nullable=False)
    file_path = Column(String(500), nullable=True)  # Local file path
    gcs_path = Column(String(500), nullable=True)  # GCS file path
    gcs_url = Column(String(1000), nullable=True)  # GCS signed URL
    
    # Analysis status and results
    status = Column(String(20), nullable=False, default=AnalysisStatus.PENDING)
    transcript = Column(Text, nullable=True)
    analysis_results = Column(JSON, nullable=True)  # Store JSON analysis results
    error_message = Column(Text, nullable=True)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    completed_at = Column(DateTime, nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationship to user
    user = relationship("User", back_populates="analyses")
    
    # Add database indexes for better query performance
    __table_args__ = (
        Index('idx_user_status', 'user_id', 'status'),
        Index('idx_user_created', 'user_id', 'created_at'),
        Index('idx_status', 'status'),
    )


# Add analyses relationship to User model
from backend.models.user import User
User.analyses = relationship("Analysis", back_populates="user")


# Pydantic models for API
class AnalysisBase(BaseModel):
    """Base analysis model."""
    filename: str
    custom_filename: Optional[str] = None
    file_size: int


class AnalysisCreate(AnalysisBase):
    """Analysis creation model."""
    analysis_id: str
    user_id: int
    file_path: Optional[str] = None


class AnalysisUpdate(BaseModel):
    """Analysis update model."""
    status: Optional[AnalysisStatus] = None
    transcript: Optional[str] = None
    analysis_results: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    completed_at: Optional[datetime] = None
    gcs_path: Optional[str] = None
    gcs_url: Optional[str] = None


class AnalysisInDB(AnalysisBase):
    """Analysis model with database fields."""
    id: int
    analysis_id: str
    user_id: int
    status: AnalysisStatus
    transcript: Optional[str] = None
    analysis_results: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    file_path: Optional[str] = None
    gcs_path: Optional[str] = None
    gcs_url: Optional[str] = None
    created_at: datetime
    completed_at: Optional[datetime] = None
    updated_at: datetime

    class Config:
        from_attributes = True


class AnalysisResponse(AnalysisBase):
    """Analysis response model."""
    id: int
    analysis_id: str
    status: AnalysisStatus
    transcript: Optional[str] = None
    analysis_results: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    created_at: datetime
    completed_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class AnalysisListResponse(BaseModel):
    """Analysis list response model."""
    analyses: list[AnalysisResponse]
    total: int
    page: int = 1
    per_page: int = 50

