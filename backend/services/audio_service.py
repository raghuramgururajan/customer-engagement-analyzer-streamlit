"""
Audio service for handling transcription and conversation analysis.
"""

import os
import asyncio
from typing import Optional, Any
from loguru import logger

from backend.core.config import settings
from backend.models.schemas import SalesAnalysisResult
from backend.services.transcription_service import TranscriptionService
from backend.services.deepgram_service import DeepgramService
from backend.agents.sales_analysis_agent import SalesAnalysisAgent


class AudioService:
    """Service for audio processing and analysis."""
    
    def __init__(self):
        self.transcription_service = TranscriptionService()
        # Initialize Deepgram only if API key is configured
        try:
            if getattr(settings, "deepgram_api_key", None):
                self.deepgram_service = DeepgramService()
                logger.info("Deepgram service initialized")
            else:
                self.deepgram_service = None
                logger.info("Deepgram API key not set - using Google STT")
        except Exception as e:
            self.deepgram_service = None
            logger.warning(f"Failed to initialize Deepgram service, will use Google STT. Error: {str(e)}")
        self.analysis_agent = SalesAnalysisAgent()
    
    async def transcribe_audio(self, file_path: str) -> tuple[str, Optional[dict]]:
        """
        Transcribe audio file to text with robust error handling.
        
        Args:
            file_path: Path to the audio file
            
        Returns:
            Tuple of (transcribed text, optional Deepgram analysis results)
        """
        try:
            logger.info(f"Starting transcription for file: {file_path}")
            
            # Check if file exists and is readable
            if not os.path.exists(file_path):
                raise FileNotFoundError(f"Audio file not found: {file_path}")
            
            # Check file size
            file_size = os.path.getsize(file_path)
            if file_size == 0:
                raise ValueError(f"Audio file is empty: {file_path}")
            
            logger.info(f"Audio file validation passed - Size: {file_size} bytes")
            
            # Prefer Deepgram if available (no diarization)
            deepgram_analysis = None
            if self.deepgram_service is not None:
                try:
                    logger.info("Using Deepgram for transcription (no diarization)")
                    # Simple transcript
                    transcript = await self.deepgram_service.transcribe_file(file_path)
                    # Extended analysis (sentiment, topics, entities, intents)
                    try:
                        deepgram_analysis = await self.deepgram_service.analyze_audio_file(file_path)
                        logger.info("Deepgram analysis retrieved successfully")
                    except Exception as e:
                        deepgram_analysis = None
                        logger.warning(f"Deepgram analysis unavailable, continuing with transcript only: {str(e)}")
                except Exception as e:
                    logger.warning(f"Deepgram transcription failed, falling back to Google STT: {str(e)}")
                    logger.info("Using Google Cloud Speech-to-Text for transcription")
                    transcript = await self.transcription_service.transcribe_file(file_path)
            else:
                # Use Google Cloud Speech-to-Text for transcription
                logger.info("Using Google Cloud Speech-to-Text for transcription")
                transcript = await self.transcription_service.transcribe_file(file_path)
            
            # Even if transcript is empty or contains fallback messages, allow processing to continue
            # The analysis agent can handle fallback transcriptions appropriately
            if not transcript:
                transcript = f"[TRANSCRIPTION UNAVAILABLE] Audio file processed but transcription service unavailable. File: {os.path.basename(file_path)}, Size: {file_size} bytes"
            
            logger.info(f"Transcription completed. Length: {len(transcript)} characters")
            return transcript.strip(), deepgram_analysis
            
        except FileNotFoundError as e:
            logger.error(f"File not found during transcription: {str(e)}")
            raise
        except Exception as e:
            logger.error(f"Error during transcription: {str(e)}")
            # Instead of failing completely, provide a fallback transcript that allows analysis to continue
            fallback_transcript = f"[TRANSCRIPTION ERROR] Audio file uploaded successfully but transcription failed: {str(e)}. " \
                                f"File: {os.path.basename(file_path) if os.path.exists(file_path) else 'unknown'}"
            logger.info(f"Using fallback transcript to allow analysis to continue")
            return fallback_transcript, None
    
    async def analyze_conversation(self, transcript: str, deepgram_analysis: Optional[dict] = None) -> SalesAnalysisResult:
        """
        Analyze sales conversation from transcript with robust error handling.
        
        Args:
            transcript: The conversation transcript (may include fallback messages)
            deepgram_analysis: Optional Deepgram analysis results for enhanced insights
            
        Returns:
            Sales analysis results (may include fallback analysis for service issues)
        """
        try:
            logger.info(f"Starting conversation analysis. Transcript length: {len(transcript)}")
            
            if not transcript or transcript.strip() == "":
                raise ValueError("Cannot analyze empty transcript")
            
            # Check if this is a fallback transcript (contains error/fallback messages)
            is_fallback_transcript = any(marker in transcript for marker in [
                "[FALLBACK TRANSCRIPTION]", "[TRANSCRIPTION ERROR]", "[TRANSCRIPTION UNAVAILABLE]"
            ])
            
            if is_fallback_transcript:
                logger.info("Detected fallback transcript - providing basic analysis")
                # Use agent's basic result to match schema
                return self.analysis_agent._get_basic_analysis_result(transcript)
            
            # Analyze using LangGraph agent for normal transcripts with Deepgram insights
            analysis_result = await self.analysis_agent.analyze_conversation(transcript, deepgram_analysis)
            
            logger.info("Conversation analysis completed successfully")
            return analysis_result
            
        except Exception as e:
            logger.error(f"Error during conversation analysis: {str(e)}")
            # Provide a schema-correct fallback analysis result
            logger.info("Creating fallback analysis result due to analysis error")
            return self.analysis_agent._get_basic_analysis_result(transcript)
    
    async def process_audio_file(self, file_path: str) -> tuple[str, SalesAnalysisResult]:
        """
        Complete audio processing pipeline: transcription + analysis with robust error handling.
        
        This method ensures that valid audio files are always processed successfully,
        even if individual services (transcription, analysis) have issues.
        
        Args:
            file_path: Path to the audio file
            
        Returns:
            Tuple of (transcript, analysis_result) - always returns valid results
        """
        try:
            logger.info(f"Starting complete audio processing for: {file_path}")
            
            # Validate file before processing
            if not os.path.exists(file_path):
                raise FileNotFoundError(f"Audio file not found: {file_path}")
            
            file_size = os.path.getsize(file_path)
            if file_size == 0:
                raise ValueError(f"Audio file is empty: {file_path}")
            
            logger.info(f"Processing audio file - Path: {file_path}, Size: {file_size} bytes")
            
            # Step 1: Transcribe (with fallback handling built-in)
            transcript = await self.transcribe_audio(file_path)
            
            # Step 2: Analyze (with fallback handling built-in)
            analysis_result = await self.analyze_conversation(transcript)
            
            logger.info("Complete audio processing finished successfully")
            return transcript, analysis_result
            
        except (FileNotFoundError, ValueError) as e:
            # These are critical errors that should stop processing
            logger.error(f"Critical error during audio processing: {str(e)}")
            raise
        except Exception as e:
            logger.error(f"Unexpected error during audio processing: {str(e)}")
            # For unexpected errors, provide fallback results to ensure upload doesn't fail
            logger.info("Creating fallback results for unexpected error")
            
            fallback_transcript = f"[PROCESSING ERROR] Audio file uploaded but processing failed: {str(e)}. File: {os.path.basename(file_path) if os.path.exists(file_path) else 'unknown'}"
            
            from backend.models.schemas import SalesAnalysisResult
            fallback_analysis = SalesAnalysisResult(
                overall_sentiment="neutral",
                customer_satisfaction=0.5,
                sales_effectiveness=0.5,
                key_topics=["Processing Error"],
                action_items=["Review system configuration", "Check service availability"],
                summary=f"Audio file was uploaded but processing encountered an unexpected error: {str(e)}. Please check system configuration.",
                conversation_flow=["File uploaded", "Processing attempted", "Unexpected error occurred"],
                speaker_analysis={
                    "dominant_speaker": "unknown",
                    "talk_time_ratio": {"speaker_1": 0.5, "speaker_2": 0.5}
                },
                recommendations=[
                    "Check system logs for detailed error information",
                    "Verify all required dependencies are installed",
                    "Contact system administrator if the issue persists"
                ]
            )
            
            return fallback_transcript, fallback_analysis

