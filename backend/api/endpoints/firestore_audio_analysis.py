"""
Audio analysis endpoints using Firestore.
"""

import os
import uuid
import asyncio
from datetime import datetime, timedelta
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status, Query, BackgroundTasks
from fastapi.responses import JSONResponse
from loguru import logger

from backend.core.config import settings
from backend.core.firestore_db import get_firestore_client
from backend.models.firestore_user import UserResponse
from backend.models.firestore_analysis import (
    FirestoreAnalysis, AnalysisCreate, AnalysisUpdate, AnalysisResponse, AnalysisListResponse
)
from backend.models.schemas import AnalysisStatus, SignedUrlRequest, SignedUrlResponse
from backend.api.endpoints.firestore_auth import get_current_active_user
from backend.services.storage_service import StorageService
from backend.services.transcription_service import TranscriptionService
from backend.services.url_download_service import URLDownloadService
from backend.services.text_extraction_service import TextExtractionService
from backend.services.claude_content_moderation_service import ClaudeContentModerationService
from backend.agents.sales_analysis_agent import SalesAnalysisAgent
from backend.models.schemas import AudioUploadRequest
from pydantic import BaseModel

router = APIRouter()


class TextAnalysisRequest(BaseModel):
    """Request model for text analysis."""
    text: str
    filename: Optional[str] = "text_analysis.txt"


class FileAnalysisRequest(BaseModel):
    """Request model for file-based text analysis."""
    filename: Optional[str] = None


@router.post("/upload-audio", response_model=AnalysisResponse)
async def upload_audio(
    file: UploadFile = File(...),
    context_file: Optional[UploadFile] = File(None),
    current_user: UserResponse = Depends(get_current_active_user)
):
    """Upload audio file for analysis."""
    try:
        logger.info(f"=== UPLOAD REQUEST RECEIVED ===")
        logger.info(f"User: {current_user.email}")
        logger.info(f"File: {file.filename}")
        logger.info(f"Content type: {file.content_type}")
        logger.info(f"Has context file: {context_file is not None}")
        logger.info(f"================================")
        
        # Validate file has a filename
        if not file.filename:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No filename provided"
            )
        
        # Validate file type
        file_extension = os.path.splitext(file.filename)[1].lower()
        if file_extension not in settings.allowed_audio_extensions_list:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"File type {file_extension} not allowed. Allowed types: {', '.join(settings.allowed_audio_extensions_list)}"
            )
        
        # Read and validate file content with error handling
        try:
            content = await file.read()
            file_size = len(content)
            
            # Validate file is not empty
            if file_size == 0:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Uploaded file is empty"
                )
                
            # Validate file size
            if file_size > settings.max_file_size:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"File size {file_size} exceeds maximum allowed size {settings.max_file_size}"
                )
                
            logger.info(f"File validation passed - Name: {file.filename}, Size: {file_size} bytes, Type: {file_extension}")
            
        except HTTPException:
            raise  # Re-raise HTTP exceptions as-is
        except Exception as e:
            logger.error(f"Error reading uploaded file: {str(e)}")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Error reading uploaded file: {str(e)}"
            )
        
        # Content moderation check - use fail-open approach for robustness
        temp_file_path = None
        try:
            moderation_service = ClaudeContentModerationService()
            if moderation_service.is_content_moderation_available():
                logger.info(f"Starting content moderation for file: {file.filename}")
                
                # Save file temporarily for content analysis
                temp_file_path = os.path.join(settings.upload_dir, f"temp_{uuid.uuid4()}_{file.filename}")
                with open(temp_file_path, "wb") as f:
                    f.write(content)
                
                # Analyze content for inappropriate material with timeout
                moderation_result = await asyncio.wait_for(
                    moderation_service.analyze_audio_content(temp_file_path),
                    timeout=120.0  # 2 minute timeout for content moderation
                )
                
                logger.info(f"Content moderation result: {moderation_result}")
                
                # Check if content is appropriate
                if not moderation_result.get("is_appropriate", True):
                    warning_message = moderation_result.get("warning_message", "Content appears to be inappropriate for business analysis.")
                    logger.warning(f"Content blocked by moderation: {warning_message}")
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail={
                            "error": "Inappropriate content detected",
                            "message": warning_message,
                            "reasons": moderation_result.get("reasons", []),
                            "confidence": moderation_result.get("confidence", 0.0)
                        }
                    )
                else:
                    logger.info("Content passed moderation - proceeding with upload")
            else:
                logger.info("Content moderation service not available - skipping content analysis")
        except HTTPException:
            # Re-raise HTTP exceptions (inappropriate content) as-is
            raise
        except asyncio.TimeoutError:
            logger.warning("Content moderation timed out - allowing upload to proceed")
        except Exception as e:
            logger.warning(f"Content moderation check failed (allowing upload to proceed): {str(e)}")
            # Continue with upload if moderation fails (fail-open approach)
        finally:
            # Clean up temp file if it exists
            if temp_file_path and os.path.exists(temp_file_path):
                try:
                    os.remove(temp_file_path)
                    logger.debug(f"Cleaned up temp file: {temp_file_path}")
                except Exception as e:
                    logger.warning(f"Failed to clean up temp file {temp_file_path}: {e}")
        
        # Generate analysis ID
        analysis_id = str(uuid.uuid4())
        
        # Handle context file if provided
        context_file_path = None
        if context_file:
            # Validate context file type
            context_extension = os.path.splitext(context_file.filename)[1].lower()
            if context_extension not in ['.pdf', '.txt']:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Context file type {context_extension} not allowed. Allowed types: .pdf, .txt"
                )
            
            # Validate context file size (10MB limit)
            context_content = await context_file.read()
            context_file_size = len(context_content)
            if context_file_size > 10 * 1024 * 1024:  # 10MB
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Context file size {context_file_size} exceeds maximum allowed size 10MB"
                )
            
            # Save context file locally
            context_file_path = os.path.join(settings.upload_dir, f"{analysis_id}_context_{context_file.filename}")
            with open(context_file_path, "wb") as f:
                f.write(context_content)
        
        # Save file locally first
        local_file_path = os.path.join(settings.upload_dir, f"{analysis_id}_{file.filename}")
        with open(local_file_path, "wb") as f:
            f.write(content)
        
        # Create analysis record in Firestore
        db = get_firestore_client()
        analysis_ops = FirestoreAnalysis(db)
        
        analysis_data = AnalysisCreate(
            analysis_id=analysis_id,
            user_id=current_user.id,
            filename=file.filename,
            file_size=file_size,
            file_path=local_file_path
        )
        
        doc_id = await analysis_ops.create_analysis(analysis_data)
        
        # Start background processing
        asyncio.create_task(process_audio_analysis(analysis_id, current_user.id, local_file_path, context_file_path))
        
        # Return initial analysis record
        analysis_record = await analysis_ops.get_analysis_by_id(analysis_id, current_user.id)
        logger.info(f"Upload successful - Analysis ID: {analysis_id}")
        return AnalysisResponse.from_firestore(doc_id, analysis_record)
        
    except HTTPException:
        # Re-raise HTTP exceptions as-is
        raise
    except Exception as e:
        logger.error(f"Unexpected error in upload_audio endpoint: {str(e)}")
        logger.error(f"Error type: {type(e)}")
        import traceback
        logger.error(f"Traceback: {traceback.format_exc()}")
        
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "error": "Upload processing failed",
                "message": f"An unexpected error occurred during upload: {str(e)}",
                "type": "internal_server_error"
            }
        )


async def process_audio_analysis(analysis_id: str, user_id: str, file_path: str, context_file_path: Optional[str] = None):
    """Background task to process audio analysis."""
    db = get_firestore_client()
    analysis_ops = FirestoreAnalysis(db)
    
    try:
        # Update status to processing with 0% progress
        await analysis_ops.update_analysis(
            analysis_id, user_id, 
            AnalysisUpdate(status=AnalysisStatus.PROCESSING, progress=0)
        )
        
        # Initialize services
        storage_service = StorageService()
        analysis_agent = SalesAnalysisAgent()
        
        # Initialize Deepgram service for transcription and analysis
        from backend.services.deepgram_service import DeepgramService
        deepgram_service = DeepgramService()
        
        # Step 1: Upload to GCS (25% progress)
        gcs_path = await storage_service.upload_audio_file(user_id, file_path, os.path.basename(file_path))
        gcs_url = await storage_service.generate_signed_url(gcs_path) if gcs_path else None
        
        # Update with GCS info and progress
        await analysis_ops.update_analysis(
            analysis_id, user_id,
            AnalysisUpdate(gcs_path=gcs_path, gcs_url=gcs_url, progress=25)
        )
        
        # Step 2: Perform Deepgram intelligent analysis (40% progress)
        deepgram_analysis = None
        transcript = ""
        
        # Always try Deepgram first - it's the primary service
        try:
            logger.info(f"Starting Deepgram analysis for file: {file_path}")
            deepgram_analysis = await deepgram_service.analyze_audio_file(file_path)
            transcript = deepgram_analysis.get("transcript", "")
            logger.info(f"Deepgram analysis completed successfully. Transcript length: {len(transcript)}")
        except Exception as e:
            logger.error(f"Deepgram analysis failed: {str(e)}")
            import traceback
            logger.error(f"Deepgram error traceback: {traceback.format_exc()}")
            
            # Only fallback to Google Speech if Deepgram is completely unavailable
            if not deepgram_service.is_deepgram_available():
                logger.warning("Deepgram not available, using Google Speech-to-Text as fallback")
                try:
                    logger.info(f"Starting Google Speech-to-Text fallback for file: {file_path}")
                    transcript = await transcription_service.transcribe_file(file_path)
                    logger.info(f"Google Speech-to-Text completed successfully. Transcript length: {len(transcript)}")
                    deepgram_analysis = None  # No Deepgram analysis available
                except Exception as speech_error:
                    logger.error(f"Google Speech-to-Text also failed: {str(speech_error)}")
                    logger.error(f"Speech-to-Text error traceback: {traceback.format_exc()}")
                    
                    # Update analysis with detailed error information
                    await analysis_ops.update_analysis(
                        analysis_id, user_id,
                        AnalysisUpdate(
                            status=AnalysisStatus.FAILED,
                            error_message=f"Both transcription services failed. Deepgram: {str(e)}. Google Speech: {str(speech_error)}",
                            progress=0
                        )
                    )
                    
                    raise HTTPException(
                        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                        detail={
                            "error": "Transcription services unavailable",
                            "message": "Both Deepgram and Google Speech-to-Text services failed. Please check your API keys and service configuration.",
                            "deepgram_error": str(e),
                            "speech_error": str(speech_error)
                        }
                    )
            else:
                # Deepgram is available but failed - try Google Speech as backup
                logger.warning("Deepgram failed but is available, trying Google Speech-to-Text as backup")
                try:
                    logger.info(f"Starting Google Speech-to-Text backup for file: {file_path}")
                    transcript = await transcription_service.transcribe_file(file_path)
                    logger.info(f"Google Speech-to-Text backup completed successfully. Transcript length: {len(transcript)}")
                    deepgram_analysis = None  # No Deepgram analysis available
                except Exception as speech_error:
                    logger.error(f"Google Speech-to-Text backup also failed: {str(speech_error)}")
                    logger.error(f"Speech-to-Text backup error traceback: {traceback.format_exc()}")
                    
                    # Update analysis with detailed error information
                    await analysis_ops.update_analysis(
                        analysis_id, user_id,
                        AnalysisUpdate(
                            status=AnalysisStatus.FAILED,
                            error_message=f"All transcription services failed. Deepgram: {str(e)}. Google Speech: {str(speech_error)}",
                            progress=0
                        )
                    )
                    
                    raise HTTPException(
                        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                        detail={
                            "error": "Transcription failed",
                            "message": f"Primary transcription service (Deepgram) failed: {str(e)}. Backup service (Google Speech) also failed: {str(speech_error)}",
                            "deepgram_error": str(e),
                            "speech_error": str(speech_error)
                        }
                    )
        
        # Update with transcript and progress
        await analysis_ops.update_analysis(
            analysis_id, user_id,
            AnalysisUpdate(transcript=transcript, progress=50)
        )
        
        # Step 2.5: Process context file if provided
        context_text = ""
        if context_file_path and os.path.exists(context_file_path):
            try:
                from backend.services.text_extraction_service import TextExtractionService
                text_service = TextExtractionService()
                
                # Create a mock UploadFile object for the context file
                class MockUploadFile:
                    def __init__(self, file_path):
                        self.filename = os.path.basename(file_path)
                        with open(file_path, 'rb') as f:
                            self.content = f.read()
                    
                    async def read(self):
                        return self.content
                    
                    async def seek(self, position):
                        pass
                
                mock_context_file = MockUploadFile(context_file_path)
                context_text = await text_service.extract_text_from_file(mock_context_file)
                logger.info(f"Context file processed successfully: {len(context_text)} characters")
            except Exception as e:
                logger.warning(f"Failed to process context file: {str(e)}")
        
        # Step 3: Perform sales analysis with Deepgram data and context (75% progress)
        # Combine transcript with context for enhanced analysis
        enhanced_transcript = transcript
        if context_text:
            enhanced_transcript = f"CONTEXT:\n{context_text}\n\nCONVERSATION:\n{transcript}"
        
        analysis_results = await analysis_agent.analyze_conversation(enhanced_transcript, deepgram_analysis)
        
        # Update progress before saving results
        await analysis_ops.update_analysis(
            analysis_id, user_id,
            AnalysisUpdate(progress=75)
        )
        
        # Step 4: Save analysis results to GCS (90% progress)
        import json
        # Convert results to dict and ensure all nested objects are serializable
        if hasattr(analysis_results, 'dict'):
            results_dict = analysis_results.dict()
        elif hasattr(analysis_results, 'model_dump'):
            results_dict = analysis_results.model_dump()
        else:
            results_dict = analysis_results
        
        # Convert to JSON and back to ensure all objects are serializable for Firestore
        results_json = json.dumps(results_dict, default=str)
        results_dict = json.loads(results_json)  # This ensures all values are JSON-compatible
        
        results_path = await storage_service.upload_analysis_results(user_id, analysis_id, results_json)
        logger.info(f"URL Upload - Analysis results dict - sales_opportunities: {results_dict.get('sales_opportunities')}, agent_effectiveness_score: {results_dict.get('agent_effectiveness_score')}")
        
        # Update with final results and 100% progress
        logger.info(f"Updating Firestore with completed status for analysis: {analysis_id}, user_id: {user_id}")
        try:
            update_success = await analysis_ops.update_analysis(
                analysis_id, user_id,
                AnalysisUpdate(
                    status=AnalysisStatus.COMPLETED,
                    analysis_results=results_dict,
                    completed_at=datetime.utcnow(),
                    progress=100
                )
            )
            if update_success:
                logger.info(f"Successfully updated Firestore - Analysis {analysis_id} marked as COMPLETED")
            else:
                logger.error(f"Failed to update Firestore - Analysis {analysis_id} not found or update failed")
                raise Exception(f"Firestore update returned False for analysis {analysis_id}")
        except Exception as update_error:
            logger.error(f"Failed to update Firestore for analysis {analysis_id}: {str(update_error)}")
            raise
        
        # Clean up local files
        if os.path.exists(file_path):
            os.remove(file_path)
        
        # Clean up context file if it exists
        if context_file_path and os.path.exists(context_file_path):
            os.remove(context_file_path)
            
    except Exception as e:
        # Update with detailed error information
        import traceback
        error_traceback = traceback.format_exc()
        logger.error(f"Background processing failed for analysis {analysis_id}: {str(e)}")
        logger.error(f"Error traceback: {error_traceback}")
        
        await analysis_ops.update_analysis(
            analysis_id, user_id,
            AnalysisUpdate(
                status=AnalysisStatus.FAILED,
                error_message=f"Processing failed: {str(e)}",
                progress=0
            )
        )
        
        # Clean up files on error
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
            if context_file_path and os.path.exists(context_file_path):
                os.remove(context_file_path)
        except Exception as cleanup_error:
            logger.warning(f"Failed to clean up files after error: {cleanup_error}")
        
        logger.error(f"Analysis {analysis_id} failed with error: {str(e)}")


async def process_text_analysis(analysis_id: str, user_id: str, text_content: str):
    """Background task to process text analysis."""
    db = get_firestore_client()
    analysis_ops = FirestoreAnalysis(db)
    
    try:
        # Update status to processing with 0% progress
        await analysis_ops.update_analysis(
            analysis_id, user_id, 
            AnalysisUpdate(status=AnalysisStatus.PROCESSING, progress=0)
        )
        
        # Initialize services
        storage_service = StorageService()
        analysis_agent = SalesAnalysisAgent()
        
        # Step 1: Upload text to GCS (25% progress)
        gcs_path = await storage_service.upload_text_file(user_id, text_content, f"{analysis_id}_text.txt")
        gcs_url = await storage_service.generate_signed_url(gcs_path) if gcs_path else None
        
        # Update with GCS info and progress
        await analysis_ops.update_analysis(
            analysis_id, user_id,
            AnalysisUpdate(gcs_path=gcs_path, gcs_url=gcs_url, progress=25)
        )
        
        # Step 2: Perform sales analysis with text content (75% progress)
        analysis_results = await analysis_agent.analyze_conversation(text_content, None)
        
        # Update progress before saving results
        await analysis_ops.update_analysis(
            analysis_id, user_id,
            AnalysisUpdate(progress=75)
        )
        
        # Step 3: Save analysis results to GCS (90% progress)
        import json
        results_json = json.dumps(analysis_results, default=str)
        results_path = await storage_service.upload_analysis_results(user_id, analysis_id, results_json)
        
        # Update with final results and 100% progress
        await analysis_ops.update_analysis(
            analysis_id, user_id,
            AnalysisUpdate(
                status=AnalysisStatus.COMPLETED,
                analysis_results=analysis_results.dict() if hasattr(analysis_results, 'dict') else analysis_results,
                completed_at=datetime.utcnow(),
                progress=100
            )
        )
        
        logger.info(f"Text analysis completed successfully for {analysis_id}")
        
    except Exception as e:
        logger.error(f"Error processing text analysis {analysis_id}: {str(e)}")
        # Update with error
        await analysis_ops.update_analysis(
            analysis_id, user_id,
            AnalysisUpdate(
                status=AnalysisStatus.FAILED,
                error_message=str(e),
                completed_at=datetime.utcnow()
            )
        )


@router.post("/get-upload-url", response_model=SignedUrlResponse)
async def get_upload_url(
    request: SignedUrlRequest,
    current_user: UserResponse = Depends(get_current_active_user)
):
    """
    Generate a signed URL for direct upload to Google Cloud Storage.
    This bypasses Cloud Run's 32MB request limit.
    """
    try:
        logger.info(f"=== SIGNED URL REQUEST ===")
        logger.info(f"User: {current_user.email}")
        logger.info(f"File: {request.filename}")
        logger.info(f"Size: {request.file_size} bytes")
        logger.info(f"Content type: {request.content_type}")
        logger.info(f"=========================")
        
        # Validate file type
        file_extension = os.path.splitext(request.filename)[1].lower()
        if file_extension not in settings.allowed_audio_extensions_list:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"File type {file_extension} not allowed. Allowed types: {', '.join(settings.allowed_audio_extensions_list)}"
            )
        
        # Check file size (now supporting much larger files)
        if request.file_size > settings.max_file_size:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"File too large. Maximum size: {settings.max_file_size / (1024*1024):.1f}MB"
            )
        
        # Generate unique analysis ID
        analysis_id = str(uuid.uuid4())
        
        # Generate unique filename with analysis ID
        unique_filename = f"{analysis_id}{file_extension}"
        
        # Initialize storage service
        storage_service = StorageService()
        
        # Generate signed URL for upload
        logger.info(f"Generating signed URL for user {current_user.id}, file: {unique_filename}")
        result = await storage_service.generate_upload_signed_url(
            user_id=current_user.id,
            filename=unique_filename,
            content_type=request.content_type,
            expiry_minutes=30  # 30 minutes to complete upload
        )
        
        if not result:
            logger.error("Failed to generate signed URL - storage service returned None")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to generate upload URL. Please check GCS configuration."
            )
        
        upload_url, gcs_path = result
        logger.info(f"Generated signed URL successfully: {upload_url[:100]}...")
        logger.info(f"GCS path: {gcs_path}")
        
        # Create analysis record in Firestore (pending upload)
        db = get_firestore_client()
        analysis_data = {
            "analysis_id": analysis_id,
            "user_id": current_user.id,
            "filename": request.filename,
            "custom_filename": request.custom_filename if request.custom_filename else request.filename,
            "file_size": request.file_size,
            "gcs_path": gcs_path,
            "status": AnalysisStatus.PENDING.value,
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow()
        }
        
        # Save to Firestore
        db.collection("analyses").document(analysis_id).set(analysis_data)
        
        logger.info(f"Created analysis record: {analysis_id}")
        
        return SignedUrlResponse(
            analysis_id=analysis_id,
            upload_url=upload_url,
            gcs_path=gcs_path,
            expires_at=datetime.utcnow() + timedelta(minutes=30),
            message="Upload URL generated successfully. Upload your file to the provided URL."
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error generating signed URL: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate upload URL: {str(e)}"
        )


@router.post("/confirm-upload/{analysis_id}")
async def confirm_upload(
    analysis_id: str,
    background_tasks: BackgroundTasks,
    current_user: UserResponse = Depends(get_current_active_user)
):
    """
    Confirm that file upload is complete and start processing.
    """
    try:
        logger.info(f"=== CONFIRM UPLOAD ===")
        logger.info(f"User: {current_user.email}")
        logger.info(f"Analysis ID: {analysis_id}")
        logger.info(f"======================")
        
        # Get analysis record from Firestore
        db = get_firestore_client()
        analysis_ref = db.collection("analyses").document(analysis_id)
        analysis_doc = analysis_ref.get()
        
        if not analysis_doc.exists:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Analysis not found"
            )
        
        analysis_data = analysis_doc.to_dict()
        
        # Verify ownership
        if analysis_data.get("user_id") != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied"
            )
        
        # Check if analysis is in pending state
        if analysis_data.get("status") != AnalysisStatus.PENDING.value:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Analysis is not in pending state. Current status: {analysis_data.get('status')}"
            )
        
        # Update status to processing
        analysis_ref.update({
            "status": AnalysisStatus.PROCESSING.value,
            "updated_at": datetime.utcnow()
        })
        
        # Start background processing (file is already in GCS)
        gcs_path = analysis_data.get("gcs_path")
        filename = analysis_data.get("filename")
        
        logger.info(f"Scheduling background task for analysis: {analysis_id}")
        logger.info(f"GCS Path: {gcs_path}")
        logger.info(f"Filename: {filename}")
        logger.info(f"User ID: {current_user.id}")
        
        background_tasks.add_task(
            process_gcs_audio_analysis,
            analysis_id,
            gcs_path,
            filename,
            current_user.id
        )
        
        logger.info(f"Background task scheduled successfully for analysis: {analysis_id}")
        
        return {
            "message": "Upload confirmed. Analysis started.",
            "analysis_id": analysis_id,
            "status": AnalysisStatus.PROCESSING.value
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error confirming upload: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to confirm upload: {str(e)}"
        )


@router.get("/analysis/{analysis_id}", response_model=AnalysisResponse)
async def get_analysis(
    analysis_id: str,
    current_user: UserResponse = Depends(get_current_active_user)
):
    """Get analysis by ID."""
    db = get_firestore_client()
    analysis_ops = FirestoreAnalysis(db)
    
    analysis_data = await analysis_ops.get_analysis_by_id(analysis_id, current_user.id)
    if not analysis_data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Analysis not found"
        )
    
    return AnalysisResponse.from_firestore(analysis_data["id"], analysis_data)


@router.get("/analyses", response_model=AnalysisListResponse)
async def get_user_analyses(
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=100),
    current_user: UserResponse = Depends(get_current_active_user)
):
    """Get all analyses for the current user."""
    db = get_firestore_client()
    analysis_ops = FirestoreAnalysis(db)
    
    offset = (page - 1) * per_page
    analyses_data = await analysis_ops.get_user_analyses(current_user.id, per_page, offset)
    total = await analysis_ops.count_user_analyses(current_user.id)
    
    analyses = [
        AnalysisResponse.from_firestore(data["id"], data) 
        for data in analyses_data
    ]
    
    return AnalysisListResponse(
        analyses=analyses,
        total=total,
        page=page,
        per_page=per_page
    )


@router.delete("/analysis/{analysis_id}")
async def delete_analysis(
    analysis_id: str,
    current_user: UserResponse = Depends(get_current_active_user)
):
    """Delete an analysis."""
    db = get_firestore_client()
    analysis_ops = FirestoreAnalysis(db)
    
    # Get analysis first to check ownership
    analysis_data = await analysis_ops.get_analysis_by_id(analysis_id, current_user.id)
    if not analysis_data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Analysis not found"
        )
    
    # Delete from Firestore
    success = await analysis_ops.delete_analysis(analysis_id, current_user.id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete analysis"
        )
    
    # TODO: Also delete files from GCS
    
    return {"message": "Analysis deleted successfully"}


@router.get("/user-stats")
async def get_user_stats(
    current_user: UserResponse = Depends(get_current_active_user)
):
    """Get statistics for the current user."""
    db = get_firestore_client()
    analysis_ops = FirestoreAnalysis(db)
    
    stats = await analysis_ops.get_user_stats(current_user.id)
    return stats


@router.get("/url-info")
async def get_url_info(
    url: str = Query(..., description="URL to check"),
    current_user: UserResponse = Depends(get_current_active_user)
):
    """Get information about a URL (accessibility, file type, etc.)."""
    try:
        url_service = URLDownloadService()
        
        # Use the service's get_file_info method which includes YouTube validation
        file_info = await url_service.get_file_info(url)
        
        # Handle YouTube URLs specifically
        if file_info.get('platform') == 'youtube':
            return {
                "url": url,
                "accessible": False,
                "is_video_platform": True,
                "platform": "YouTube",
                "error": file_info.get('error'),
                "message": "YouTube URLs are not supported"
            }
        
        # Handle other video platforms
        if file_info.get('platform') == 'video_platform':
            return {
                "url": url,
                "accessible": file_info.get('accessible', True),
                "is_video_platform": True,
                "platform": "Video Platform",
                "message": "Video platform URL detected. Audio will be extracted for analysis."
            }
        
        # For direct file URLs
        return {
            "url": url,
            "accessible": file_info.get('accessible', True),
            "is_video_platform": False,
            "platform": file_info.get('platform', 'direct'),
            "message": "Direct file URL detected."
        }
        
    except Exception as e:
        return {
            "url": url,
            "accessible": False,
            "error": str(e),
            "message": "Unable to access URL"
        }


@router.post("/upload-from-url", response_model=AnalysisResponse)
async def upload_from_url(
    request: AudioUploadRequest,
    background_tasks: BackgroundTasks,
    current_user: UserResponse = Depends(get_current_active_user)
):
    """Upload audio from URL (direct audio files and supported video platforms, excluding YouTube)."""
    try:
        logger.info(f"Starting URL upload for: {request.url}")
        # Content moderation check for URL
        moderation_service = ClaudeContentModerationService()
        if moderation_service.is_content_moderation_available():
            logger.info(f"Analyzing URL for content moderation: {request.url}")
            url_moderation_result = await moderation_service.analyze_url_content(request.url)
            logger.info(f"URL moderation result: {url_moderation_result}")
            
            # Check if URL is appropriate
            if not url_moderation_result.get("is_appropriate", True):
                warning_message = url_moderation_result.get("warning_message", "This URL appears to contain inappropriate content.")
                logger.warning(f"Content moderation blocked URL: {request.url} - {warning_message}")
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail={
                        "error": "Inappropriate content detected",
                        "message": warning_message,
                        "reasons": url_moderation_result.get("reasons", []),
                        "confidence": url_moderation_result.get("confidence", 0.0)
                    }
                )
        else:
            logger.warning("Content moderation service not available - skipping URL analysis")
        
        # Check file size before downloading
        import requests as req
        try:
            head_response = req.head(request.url, allow_redirects=True, timeout=10)
            content_length = head_response.headers.get('content-length')
            if content_length:
                file_size_bytes = int(content_length)
                max_size_bytes = 20 * 1024 * 1024  # 20 MB
                if file_size_bytes > max_size_bytes:
                    file_size_mb = file_size_bytes / (1024 * 1024)
                    logger.warning(f"File too large: {file_size_mb:.1f}MB (max: 20MB)")
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"File too large: {file_size_mb:.1f}MB. Maximum file size is 20MB."
                    )
        except HTTPException:
            raise
        except Exception as e:
            logger.warning(f"Could not check file size from URL: {str(e)}")
            # Continue anyway, will check after download
        
        url_service = URLDownloadService()
        
        # Download/extract audio from URL
        file_path, filename, file_size = await url_service.download_from_url(
            request.url, 
            request.filename
        )
        
        # Double-check file size after download
        if file_size:
            max_size_bytes = 20 * 1024 * 1024  # 20 MB
            if file_size > max_size_bytes:
                # Clean up downloaded file
                if os.path.exists(file_path):
                    os.remove(file_path)
                file_size_mb = file_size / (1024 * 1024)
                logger.warning(f"Downloaded file too large: {file_size_mb:.1f}MB (max: 20MB)")
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"File too large: {file_size_mb:.1f}MB. Maximum file size is 20MB."
                )
        
        # Additional content moderation for downloaded audio
        if moderation_service.is_content_moderation_available():
            logger.info(f"Analyzing downloaded audio for content moderation: {file_path}")
            try:
                audio_moderation_result = await moderation_service.analyze_audio_content(file_path)
                logger.info(f"Audio moderation result: {audio_moderation_result}")
                
                # Check if audio content is appropriate
                if not audio_moderation_result.get("is_appropriate", True):
                    logger.warning(f"Audio content moderation blocked: {audio_moderation_result}")
                    # Clean up downloaded file
                    if os.path.exists(file_path):
                        os.remove(file_path)
                    
                    warning_message = audio_moderation_result.get("warning_message", "The audio content appears to be inappropriate for business analysis.")
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail={
                            "error": "Inappropriate content detected",
                            "message": warning_message,
                            "reasons": audio_moderation_result.get("reasons", []),
                            "confidence": audio_moderation_result.get("confidence", 0.0)
                        }
                    )
            except HTTPException:
                # Re-raise HTTPException (content moderation blocks) as-is
                raise
            except Exception as e:
                logger.error(f"Error during audio content moderation: {str(e)}")
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail={
                        "error": "Content moderation failed",
                        "message": "Unable to analyze audio content for appropriateness"
                    }
                )
        
        # Generate analysis ID
        analysis_id = str(uuid.uuid4())
        
        # Create analysis record in Firestore
        db = get_firestore_client()
        analysis_ops = FirestoreAnalysis(db)
        
        analysis_data = AnalysisCreate(
            analysis_id=analysis_id,
            user_id=current_user.id,
            filename=filename,
            custom_filename=request.filename if request.filename else filename,
            file_size=file_size,
            file_path=file_path
        )
        
        doc_id = await analysis_ops.create_analysis(analysis_data)
        logger.info(f"Created Firestore analysis record with doc_id: {doc_id}, analysis_id: {analysis_id}")
        
        # Start background processing using BackgroundTasks
        logger.info(f"Scheduling background task for URL analysis: {analysis_id}")
        background_tasks.add_task(
            process_audio_analysis,
            analysis_id,
            current_user.id,
            file_path
        )
        logger.info(f"Background task scheduled successfully for URL analysis: {analysis_id}")
        
        # Return initial analysis record
        analysis_record = await analysis_ops.get_analysis_by_id(analysis_id, current_user.id)
        return AnalysisResponse.from_firestore(doc_id, analysis_record)
        
    except Exception as e:
        logger.error(f"Error in upload_from_url: {str(e)}")
        logger.error(f"Error type: {type(e)}")
        import traceback
        logger.error(f"Traceback: {traceback.format_exc()}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to process URL: {str(e)}"
        )


@router.post("/analyze-text", response_model=AnalysisResponse)
async def analyze_text(
    request: TextAnalysisRequest,
    current_user: UserResponse = Depends(get_current_active_user)
):
    """
    Analyze text content for sales conversation insights.
    """
    try:
        # Generate unique analysis ID
        analysis_id = str(uuid.uuid4())
        
        # Create analysis record
        analysis_data = AnalysisCreate(
            id=analysis_id,
            user_id=current_user.id,
            filename=request.filename,
            file_type="text",
            status=AnalysisStatus.PROCESSING,
            created_at=datetime.utcnow(),
            progress=0
        )
        
        doc_id = await analysis_ops.create_analysis(analysis_data)
        
        # Start background processing for text analysis
        asyncio.create_task(process_text_analysis(analysis_id, current_user.id, request.text))
        
        # Return initial analysis record
        analysis_record = await analysis_ops.get_analysis_by_id(analysis_id, current_user.id)
        return AnalysisResponse.from_firestore(doc_id, analysis_record)
        
    except Exception as e:
        logger.error(f"Error in text analysis endpoint: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to process text: {str(e)}"
        )


@router.post("/analyze-file", response_model=AnalysisResponse)
async def analyze_file(
    file: UploadFile = File(...),
    current_user: UserResponse = Depends(get_current_active_user)
):
    """
    Analyze text/PDF file content for sales conversation insights.
    """
    try:
        # Initialize text extraction service
        text_service = TextExtractionService()
        
        # Check if file type is supported
        if not text_service.is_supported_file_type(file.filename):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported file type. Supported types: {', '.join(text_service.get_supported_extensions())}"
            )
        
        # Extract text from file
        extracted_text = await text_service.extract_text_from_file(file)
        if not extracted_text:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Failed to extract text from file"
            )
        
        # Generate unique analysis ID
        analysis_id = str(uuid.uuid4())
        
        # Create analysis record
        analysis_data = AnalysisCreate(
            id=analysis_id,
            user_id=current_user.id,
            filename=file.filename or "uploaded_file",
            file_type="text",
            status=AnalysisStatus.PROCESSING,
            created_at=datetime.utcnow(),
            progress=0
        )
        
        doc_id = await analysis_ops.create_analysis(analysis_data)
        
        # Start background processing for text analysis
        asyncio.create_task(process_text_analysis(analysis_id, current_user.id, extracted_text))
        
        # Return initial analysis record
        analysis_record = await analysis_ops.get_analysis_by_id(analysis_id, current_user.id)
        return AnalysisResponse.from_firestore(doc_id, analysis_record)
        
    except Exception as e:
        logger.error(f"Error in file analysis endpoint: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to process file: {str(e)}"
        )


async def process_gcs_audio_analysis(analysis_id: str, gcs_path: str, original_filename: str, user_id: str):
    """Background task to process audio analysis from GCS file."""
    try:
        logger.info(f"=== GCS PROCESSING START ===")
        logger.info(f"Analysis ID: {analysis_id}")
        logger.info(f"GCS Path: {gcs_path}")
        logger.info(f"User ID: {user_id}")
        logger.info(f"============================")
        
        # Get Firestore client
        db = get_firestore_client()
        analysis_ref = db.collection("analyses").document(analysis_id)
        
        # Update status to processing
        analysis_ref.update({
            "status": AnalysisStatus.PROCESSING.value,
            "updated_at": datetime.utcnow()
        })
        
        # Initialize services
        storage_service = StorageService()
        from backend.services.deepgram_service import DeepgramService
        transcription_service = DeepgramService()
        analysis_agent = SalesAnalysisAgent()
        
        # Step 1: Download file from GCS to temporary location for processing
        temp_dir = os.path.join(settings.upload_dir, f"user_{user_id}")
        os.makedirs(temp_dir, exist_ok=True)
        temp_filename = f"temp_{analysis_id}_{original_filename}"
        temp_file_path = os.path.join(temp_dir, temp_filename)
        
        # Download from GCS
        if not await download_from_gcs(gcs_path, temp_file_path, storage_service):
            raise Exception("Failed to download file from GCS")
        
        logger.info(f"Downloaded file from GCS to: {temp_file_path}")
        
        # Step 2: Transcribe audio using Deepgram
        logger.info("Starting Deepgram transcription...")
        transcript = await transcription_service.transcribe_file(temp_file_path)
        
        # Update with transcript
        analysis_ref.update({
            "transcript": transcript,
            "updated_at": datetime.utcnow()
        })
        
        logger.info(f"Transcription completed: {len(transcript)} characters")
        
        # Step 3: Analyze conversation
        logger.info("Starting conversation analysis...")
        analysis_results = await analysis_agent.analyze_conversation(transcript)
        
        # Convert analysis results to dict for JSON storage
        if hasattr(analysis_results, 'dict'):
            results_dict = analysis_results.dict()
        elif hasattr(analysis_results, 'model_dump'):
            results_dict = analysis_results.model_dump()
        else:
            results_dict = analysis_results
        
        # Step 4: Upload analysis results to GCS if configured
        if storage_service.is_gcs_available() and results_dict:
            import json
            results_json = json.dumps(results_dict, indent=2, default=str)
            await storage_service.upload_analysis_results(user_id, analysis_id, results_json)
        
        # Update analysis with completion
        analysis_ref.update({
            "analysis_results": results_dict,
            "status": AnalysisStatus.COMPLETED.value,
            "completed_at": datetime.utcnow(),
            "updated_at": datetime.utcnow()
        })
        
        logger.info(f"Analysis completed successfully: {analysis_id}")
        
    except Exception as e:
        logger.error(f"Error in GCS processing: {str(e)}")
        
        # Update analysis with error
        try:
            db = get_firestore_client()
            analysis_ref = db.collection("analyses").document(analysis_id)
            analysis_ref.update({
                "status": AnalysisStatus.FAILED.value,
                "error_message": str(e),
                "completed_at": datetime.utcnow(),
                "updated_at": datetime.utcnow()
            })
        except Exception as update_error:
            logger.error(f"Failed to update error status: {str(update_error)}")
    
    finally:
        # Clean up temporary file
        if 'temp_file_path' in locals() and os.path.exists(temp_file_path):
            try:
                os.remove(temp_file_path)
                logger.info(f"Cleaned up temporary file: {temp_file_path}")
            except Exception as cleanup_error:
                logger.error(f"Failed to clean up temporary file: {str(cleanup_error)}")


async def download_from_gcs(gcs_path: str, local_path: str, storage_service: StorageService) -> bool:
    """Download a file from GCS to local path."""
    try:
        if not storage_service.bucket:
            logger.error("GCS bucket not available")
            return False
        
        blob = storage_service.bucket.blob(gcs_path)
        await asyncio.to_thread(blob.download_to_filename, local_path)
        logger.info(f"Downloaded {gcs_path} to {local_path}")
        return True
        
    except Exception as e:
        logger.error(f"Error downloading from GCS: {str(e)}")
        return False

