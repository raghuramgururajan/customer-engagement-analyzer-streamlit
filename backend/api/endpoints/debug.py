"""
Debug endpoints for troubleshooting deployment issues.
"""

import os
import sys
from datetime import datetime
from fastapi import APIRouter, Depends
from backend.core.config import settings
from backend.models.firestore_user import UserResponse
from backend.api.endpoints.firestore_auth import get_current_active_user

router = APIRouter()


@router.get("/test-upload")
async def test_upload_endpoint(
    current_user: UserResponse = Depends(get_current_active_user)
):
    """Test endpoint to verify upload functionality without actual file processing."""
    return {
        "status": "success",
        "message": "Upload endpoint is accessible",
        "user": {
            "id": current_user.id,
            "email": current_user.email,
            "username": current_user.username
        },
        "timestamp": datetime.utcnow().isoformat(),
        "environment": {
            "upload_dir": settings.upload_dir,
            "upload_dir_exists": os.path.exists(settings.upload_dir),
            "upload_dir_writable": os.access(settings.upload_dir, os.W_OK) if os.path.exists(settings.upload_dir) else False,
            "max_file_size": settings.max_file_size,
            "allowed_extensions": settings.allowed_audio_extensions_list
        }
    }


@router.get("/test-services")
async def test_services():
    """Test the availability of various services."""
    services_status = {}
    
    # Test Deepgram
    try:
        from backend.services.deepgram_service import DeepgramService
        deepgram_service = DeepgramService()
        services_status["deepgram"] = {
            "available": deepgram_service.is_deepgram_available(),
            "api_key_configured": bool(settings.deepgram_api_key)
        }
    except Exception as e:
        services_status["deepgram"] = {
            "available": False,
            "error": str(e)
        }
    
    # Test Google Speech
    try:
        from backend.services.transcription_service import TranscriptionService
        transcription_service = TranscriptionService()
        services_status["google_speech"] = {
            "available": transcription_service.client is not None,
            "project_id": getattr(transcription_service, 'project_id', None)
        }
    except Exception as e:
        services_status["google_speech"] = {
            "available": False,
            "error": str(e)
        }
    
    # Test Google Storage
    try:
        from backend.services.storage_service import StorageService
        storage_service = StorageService()
        services_status["google_storage"] = {
            "available": storage_service.is_gcs_available(),
            "bucket_name": settings.gcs_bucket_name
        }
    except Exception as e:
        services_status["google_storage"] = {
            "available": False,
            "error": str(e)
        }
    
    # Test Firestore
    try:
        from backend.core.firestore_db import get_firestore_client
        db = get_firestore_client()
        services_status["firestore"] = {
            "available": db is not None,
            "project_id": settings.google_cloud_project
        }
    except Exception as e:
        services_status["firestore"] = {
            "available": False,
            "error": str(e)
        }
    
    return {
        "status": "success",
        "timestamp": datetime.utcnow().isoformat(),
        "services": services_status
    }


@router.get("/test-auth")
async def test_auth(
    current_user: UserResponse = Depends(get_current_active_user)
):
    """Test authentication functionality."""
    return {
        "status": "success",
        "message": "Authentication is working",
        "user": {
            "id": current_user.id,
            "email": current_user.email,
            "username": current_user.username,
            "full_name": current_user.full_name
        },
        "timestamp": datetime.utcnow().isoformat()
    }
