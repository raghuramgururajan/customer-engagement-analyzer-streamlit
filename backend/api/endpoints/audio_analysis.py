"""
API endpoints for audio analysis functionality with user authentication.
"""

import os
import uuid
import asyncio
import json
from datetime import datetime, timedelta
from typing import List
from fastapi import APIRouter, UploadFile, File, HTTPException, BackgroundTasks, Depends, Query
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from loguru import logger

from backend.core.config import settings
from backend.core.database import get_db
from backend.core.security import get_current_active_user
from backend.models.user import User
from backend.models.analysis import Analysis, AnalysisCreate, AnalysisUpdate, AnalysisResponse, AnalysisListResponse
from backend.models.schemas import (
    AudioUploadResponse, 
    AnalysisStatus,
    ErrorResponse,
    SignedUrlRequest,
    SignedUrlResponse
)
from backend.services.audio_service import AudioService
from backend.services.storage_service import StorageService

router = APIRouter()

# Initialize services
audio_service = AudioService()
storage_service = StorageService()


def is_allowed_file(filename: str) -> bool:
    """Check if the uploaded file has an allowed extension."""
    return any(filename.lower().endswith(ext) for ext in settings.allowed_audio_extensions_list)


async def process_audio_analysis(analysis_id: str, file_path: str, original_filename: str, user_id: int, db: Session):
    """Background task to process audio analysis for a specific user."""
    try:
        # Get analysis record
        analysis = db.query(Analysis).filter(Analysis.analysis_id == analysis_id).first()
        if not analysis:
            return
        
        # Update status to processing
        analysis.status = AnalysisStatus.PROCESSING
        db.commit()
        
        # Step 1: Upload to GCS if configured
        gcs_path = None
        if settings.gcs_bucket_name and not settings.local_development:
            gcs_path = await storage_service.upload_audio_file(user_id, file_path, original_filename)
            if gcs_path:
                analysis.gcs_path = gcs_path
                db.commit()
        
        # Step 2: Transcribe audio with Deepgram analysis
        transcript, deepgram_analysis = await audio_service.transcribe_audio(file_path)
        analysis.transcript = transcript
        db.commit()
        
        # Step 3: Analyze conversation with Deepgram insights
        analysis_results = await audio_service.analyze_conversation(transcript, deepgram_analysis)
        
        # Convert analysis results to dict for JSON storage
        results_dict = analysis_results.dict() if hasattr(analysis_results, 'dict') else analysis_results
        analysis.analysis_results = results_dict
        
        # Step 4: Upload analysis results to GCS if configured
        if gcs_path and analysis_results:
            results_json = json.dumps(results_dict, indent=2, default=str)
            await storage_service.upload_analysis_results(user_id, analysis_id, results_json)
        
        # Update analysis with completion
        analysis.status = AnalysisStatus.COMPLETED
        analysis.completed_at = datetime.utcnow()
        db.commit()
        
    except Exception as e:
        # Update analysis with error
        analysis = db.query(Analysis).filter(Analysis.analysis_id == analysis_id).first()
        if analysis:
            analysis.status = AnalysisStatus.FAILED
            analysis.completed_at = datetime.utcnow()
            analysis.error_message = str(e)
            db.commit()
    
    finally:
        # Clean up local file if using GCS
        if gcs_path and os.path.exists(file_path):
            os.remove(file_path)


async def process_gcs_audio_analysis(analysis_id: str, gcs_path: str, original_filename: str, user_id: int, db: Session):
    """Background task to process audio analysis from GCS file."""
    import time
    start_time = time.time()
    
    try:
        # Get analysis record
        analysis = db.query(Analysis).filter(Analysis.analysis_id == analysis_id).first()
        if not analysis:
            return
        
        # Update status to processing
        analysis.status = AnalysisStatus.PROCESSING
        db.commit()
        
        logger.info(f"Starting processing for analysis {analysis_id}")
        
        # Step 1: Download file from GCS to temporary location for processing
        download_start = time.time()
        temp_dir = storage_service.get_local_user_path(user_id)
        temp_filename = f"temp_{analysis_id}_{original_filename}"
        temp_file_path = os.path.join(temp_dir, temp_filename)
        
        # Download from GCS
        if not await download_from_gcs(gcs_path, temp_file_path):
            raise Exception("Failed to download file from GCS")
        
        download_time = time.time() - download_start
        logger.info(f"GCS download completed in {download_time:.2f} seconds")
        
        # Step 2: Transcribe audio
        transcription_start = time.time()
        transcript, deepgram_analysis = await audio_service.transcribe_audio(temp_file_path)
        analysis.transcript = transcript
        db.commit()
        
        transcription_time = time.time() - transcription_start
        logger.info(f"Transcription completed in {transcription_time:.2f} seconds")
        
        # Step 3: Analyze conversation
        analysis_start = time.time()
        analysis_results = await audio_service.analyze_conversation(transcript, deepgram_analysis)
        
        analysis_time = time.time() - analysis_start
        logger.info(f"Sales analysis completed in {analysis_time:.2f} seconds")
        
        # Convert analysis results to dict for JSON storage
        results_dict = analysis_results.dict() if hasattr(analysis_results, 'dict') else analysis_results
        analysis.analysis_results = results_dict
        
        # Step 4: Upload analysis results to GCS
        if analysis_results:
            results_json = json.dumps(results_dict, indent=2, default=str)
            await storage_service.upload_analysis_results(user_id, analysis_id, results_json)
        
        # Update analysis with completion
        total_time = time.time() - start_time
        logger.info(f"Total processing time for analysis {analysis_id}: {total_time:.2f} seconds")
        
        analysis.status = AnalysisStatus.COMPLETED
        analysis.completed_at = datetime.utcnow()
        db.commit()
        
    except Exception as e:
        # Update analysis with error
        analysis = db.query(Analysis).filter(Analysis.analysis_id == analysis_id).first()
        if analysis:
            analysis.status = AnalysisStatus.FAILED
            analysis.completed_at = datetime.utcnow()
            analysis.error_message = str(e)
            db.commit()
    
    finally:
        # Clean up temporary file
        if 'temp_file_path' in locals() and os.path.exists(temp_file_path):
            os.remove(temp_file_path)


async def download_from_gcs(gcs_path: str, local_path: str) -> bool:
    """Download a file from GCS to local path."""
    try:
        if not storage_service.bucket:
            return False
        
        blob = storage_service.bucket.blob(gcs_path)
        await asyncio.to_thread(blob.download_to_filename, local_path)
        return True
        
    except Exception as e:
        logger.error(f"Error downloading from GCS: {str(e)}")
        return False


@router.post("/get-upload-url", response_model=SignedUrlResponse)
async def get_upload_url(
    request: SignedUrlRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """
    Generate a signed URL for direct upload to Google Cloud Storage.
    This bypasses Cloud Run's 32MB request limit.
    """
    # Validate file
    if not is_allowed_file(request.filename):
        raise HTTPException(
            status_code=400,
            detail=f"File type not allowed. Supported formats: {', '.join(settings.allowed_audio_extensions_list)}"
        )
    
    # Check file size (now supporting much larger files)
    if request.file_size > settings.max_file_size:
        raise HTTPException(
            status_code=400,
            detail=f"File too large. Maximum size: {settings.max_file_size / (1024*1024):.1f}MB"
        )
    
    # Generate unique analysis ID
    analysis_id = str(uuid.uuid4())
    
    # Generate unique filename with analysis ID
    file_extension = os.path.splitext(request.filename)[1]
    unique_filename = f"{analysis_id}{file_extension}"
    
    # Generate signed URL for upload
    result = await storage_service.generate_upload_signed_url(
        user_id=current_user.id,
        filename=unique_filename,
        content_type=request.content_type,
        expiry_minutes=30  # 30 minutes to complete upload
    )
    
    if not result:
        raise HTTPException(
            status_code=500,
            detail="Failed to generate upload URL. Please check storage configuration."
        )
    
    upload_url, gcs_path = result
    
    # Create analysis record in database (pending upload)
    analysis = Analysis(
        analysis_id=analysis_id,
        user_id=current_user.id,
        filename=request.filename,
        custom_filename=request.custom_filename,
        file_size=request.file_size,
        gcs_path=gcs_path,
        status=AnalysisStatus.PENDING
    )
    
    db.add(analysis)
    db.commit()
    db.refresh(analysis)
    
    return SignedUrlResponse(
        analysis_id=analysis_id,
        upload_url=upload_url,
        gcs_path=gcs_path,
        expires_at=datetime.utcnow() + timedelta(minutes=30),
        message="Upload URL generated successfully. Upload your file to the provided URL."
    )


@router.post("/confirm-upload/{analysis_id}")
async def confirm_upload(
    analysis_id: str,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """
    Confirm that file upload is complete and start processing.
    """
    # Get analysis record
    analysis = db.query(Analysis).filter(
        Analysis.analysis_id == analysis_id,
        Analysis.user_id == current_user.id
    ).first()
    
    if not analysis:
        raise HTTPException(status_code=404, detail="Analysis not found")
    
    if analysis.status != AnalysisStatus.PENDING:
        raise HTTPException(
            status_code=400, 
            detail=f"Analysis is not in pending state. Current status: {analysis.status}"
        )
    
    # GCS path is already set correctly
    
    # Start background processing
    background_tasks.add_task(
        process_gcs_audio_analysis,
        analysis_id,
        analysis.gcs_path,
        analysis.filename,
        current_user.id,
        db
    )
    
    return {
        "message": "Upload confirmed. Analysis started.",
        "analysis_id": analysis_id,
        "status": AnalysisStatus.PROCESSING
    }


@router.post("/upload-audio", response_model=AudioUploadResponse)
async def upload_audio(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """
    Upload an audio file for sales conversation analysis.
    """
    # Validate file
    if not file.filename:
        raise HTTPException(status_code=400, detail="No file provided")
    
    if not is_allowed_file(file.filename):
        raise HTTPException(
            status_code=400,
            detail=f"File type not allowed. Supported formats: {', '.join(settings.allowed_audio_extensions_list)}"
        )
    
    # Check file size
    file_content = await file.read()
    if len(file_content) > settings.max_file_size:
        raise HTTPException(
            status_code=400,
            detail=f"File too large. Maximum size: {settings.max_file_size / (1024*1024):.1f}MB"
        )
    
    # Generate unique analysis ID
    analysis_id = str(uuid.uuid4())
    
    # Create user-specific directory for local storage
    user_upload_dir = storage_service.get_local_user_path(current_user.id)
    
    # Save file locally
    file_extension = os.path.splitext(file.filename)[1]
    local_filename = f"{analysis_id}{file_extension}"
    file_path = os.path.join(user_upload_dir, local_filename)
    
    with open(file_path, "wb") as f:
        f.write(file_content)
    
    # Create analysis record in database
    analysis_data = AnalysisCreate(
        analysis_id=analysis_id,
        user_id=current_user.id,
        filename=file.filename,
        file_size=len(file_content),
        file_path=file_path
    )
    
    analysis = Analysis(
        analysis_id=analysis_id,
        user_id=current_user.id,
        filename=file.filename,
        file_size=len(file_content),
        file_path=file_path,
        status=AnalysisStatus.PENDING
    )
    
    db.add(analysis)
    db.commit()
    db.refresh(analysis)
    
    # Start background processing
    background_tasks.add_task(
        process_audio_analysis,
        analysis_id,
        file_path,
        file.filename,
        current_user.id,
        db
    )
    
    return AudioUploadResponse(
        analysis_id=analysis_id,
        filename=file.filename,
        file_size=len(file_content),
        status=AnalysisStatus.PENDING,
        created_at=analysis.created_at,
        message="Audio file uploaded successfully. Analysis started."
    )


@router.get("/analysis/{analysis_id}", response_model=AnalysisResponse)
async def get_analysis(
    analysis_id: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """
    Get analysis results by analysis ID (only for the authenticated user).
    """
    analysis = db.query(Analysis).filter(
        Analysis.analysis_id == analysis_id,
        Analysis.user_id == current_user.id
    ).first()
    
    if not analysis:
        raise HTTPException(status_code=404, detail="Analysis not found")
    
    return AnalysisResponse.from_orm(analysis)


@router.get("/analyses", response_model=AnalysisListResponse)
async def list_analyses(
    limit: int = Query(50, le=100),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """
    List all analyses for the authenticated user with pagination.
    """
    # Get total count
    total = db.query(Analysis).filter(Analysis.user_id == current_user.id).count()
    
    # Get paginated analyses
    analyses = db.query(Analysis).filter(
        Analysis.user_id == current_user.id
    ).order_by(
        Analysis.created_at.desc()
    ).offset(offset).limit(limit).all()
    
    analysis_responses = [AnalysisResponse.from_orm(analysis) for analysis in analyses]
    
    return AnalysisListResponse(
        analyses=analysis_responses,
        total=total,
        page=(offset // limit) + 1,
        per_page=limit
    )


@router.delete("/analysis/{analysis_id}")
async def delete_analysis(
    analysis_id: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """
    Delete an analysis and its associated files (only for the authenticated user).
    """
    analysis = db.query(Analysis).filter(
        Analysis.analysis_id == analysis_id,
        Analysis.user_id == current_user.id
    ).first()
    
    if not analysis:
        raise HTTPException(status_code=404, detail="Analysis not found")
    
    # Clean up local file if it exists
    if analysis.file_path and os.path.exists(analysis.file_path):
        os.remove(analysis.file_path)
    
    # Clean up GCS file if it exists
    if analysis.gcs_path:
        await storage_service.delete_user_file(current_user.id, analysis.filename)
    
    # Remove from database
    db.delete(analysis)
    db.commit()
    
    return {"message": "Analysis deleted successfully"}


@router.get("/user-stats")
async def get_user_stats(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """
    Get statistics for the authenticated user.
    """
    # Use a single optimized query with conditional aggregation
    from sqlalchemy import func, case
    
    stats = db.query(
        func.count(Analysis.id).label('total_analyses'),
        func.sum(case((Analysis.status == AnalysisStatus.COMPLETED, 1), else_=0)).label('completed_analyses'),
        func.sum(case((Analysis.status == AnalysisStatus.PROCESSING, 1), else_=0)).label('processing_analyses'),
        func.sum(case((Analysis.status == AnalysisStatus.FAILED, 1), else_=0)).label('failed_analyses')
    ).filter(Analysis.user_id == current_user.id).first()
    
    total_analyses = stats.total_analyses or 0
    completed_analyses = stats.completed_analyses or 0
    processing_analyses = stats.processing_analyses or 0
    failed_analyses = stats.failed_analyses or 0
    
    return {
        "total_analyses": total_analyses,
        "completed_analyses": completed_analyses,
        "processing_analyses": processing_analyses,
        "failed_analyses": failed_analyses,
        "success_rate": round((completed_analyses / total_analyses * 100) if total_analyses > 0 else 0, 1)
    }

