"""
Deepgram service for intelligent audio analysis with transcription, diarization, 
summarization, topic detection, intent recognition, entity detection, and sentiment analysis.
"""

import os
import json
import asyncio
from typing import Optional, Dict, Any, List
from loguru import logger

try:
    from deepgram import DeepgramClient, PrerecordedOptions
    DEEPGRAM_AVAILABLE = True
except ImportError:
    logger.warning("Deepgram library not available. Install with: pip install deepgram-sdk")
    DEEPGRAM_AVAILABLE = False

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
from backend.core.config import settings


class DeepgramService:
    """Service for intelligent audio analysis using Deepgram."""
    
    def __init__(self):
        self.client = None
        
        if DEEPGRAM_AVAILABLE and settings.deepgram_api_key:
            try:
                self.client = DeepgramClient(settings.deepgram_api_key)
                logger.info("Deepgram client initialized successfully")
            except Exception as e:
                logger.error(f"Failed to initialize Deepgram client: {str(e)}")
                self.client = None
        else:
            if not DEEPGRAM_AVAILABLE:
                logger.warning("Deepgram SDK not available")
            if not settings.deepgram_api_key:
                logger.warning("Deepgram API key not configured")
    
    async def transcribe_file(self, file_path: str) -> str:
        """
        Simple transcription using Deepgram without diarization to avoid duplication.
        
        Args:
            file_path: Path to the audio file
            
        Returns:
            Transcribed text
        """
        if not self.client:
            error_msg = "Deepgram API key not configured. Please set DEEPGRAM_API_KEY environment variable."
            logger.error(error_msg)
            raise Exception(error_msg)
        
        try:
            logger.info(f"Starting Deepgram transcription for file: {file_path}")
            
            # Read the audio file
            with open(file_path, "rb") as audio_file:
                buffer_data = audio_file.read()
            
            # Configure Deepgram options for simple transcription without diarization
            options = PrerecordedOptions(
                model=settings.deepgram_model,
                language=settings.deepgram_language,
                smart_format=True,  # Enable smart formatting
                paragraphs=True,    # Enable paragraph detection
                diarize=False,      # Disable speaker diarization to avoid duplication
                utterances=False,   # Disable utterance segmentation
                redact=["pci", "ssn"],  # Redact sensitive information
            )
            
            # Perform the transcription using the correct API
            response = await asyncio.to_thread(
                self.client.listen.prerecorded.v("1").transcribe_file,
                {"buffer": buffer_data},
                options
            )
            
            # Extract transcript
            transcript = self._extract_simple_transcript(response)
            
            logger.info(f"Deepgram transcription completed. Length: {len(transcript)} characters")
            return transcript
            
        except Exception as e:
            logger.error(f"Error during Deepgram transcription: {str(e)}")
            raise

    async def analyze_audio_file(self, file_path: str) -> Dict[str, Any]:
        """
        Perform comprehensive audio analysis using Deepgram.
        
        Args:
            file_path: Path to the audio file
            
        Returns:
            Dictionary containing all analysis results
        """
        if not self.client:
            error_msg = "Deepgram API key not configured. Please set DEEPGRAM_API_KEY environment variable."
            logger.error(error_msg)
            raise Exception(error_msg)
        
        try:
            logger.info(f"Starting Deepgram analysis for file: {file_path}")
            
            # Read the audio file
            with open(file_path, "rb") as audio_file:
                buffer_data = audio_file.read()
            
            # Configure Deepgram options with only stable, supported parameters
            options = PrerecordedOptions(
                model=settings.deepgram_model,
                language=settings.deepgram_language,
                smart_format=True,  # Enable smart formatting
                punctuate=True,     # Add punctuation
                diarize=True,       # Enable speaker diarization
                utterances=True,    # Enable utterance segmentation
            )
            
            # Perform the analysis using the correct API
            response = await asyncio.to_thread(
                self.client.listen.prerecorded.v("1").transcribe_file,
                {"buffer": buffer_data},
                options
            )
            
            # Process the response
            analysis_results = self._process_deepgram_response(response)
            
            # Add advanced monologue detection
            monologue_analysis = self._analyze_monologue(response)
            analysis_results["monologue_analysis"] = monologue_analysis
            
            logger.info(f"Deepgram analysis completed successfully")
            logger.info(f"Monologue analysis result: {monologue_analysis}")
            return analysis_results
            
        except Exception as e:
            logger.error(f"Error during Deepgram analysis: {str(e)}")
            return await self._fallback_analysis(file_path)
    
    def _extract_simple_transcript(self, response) -> str:
        """
        Extract simple transcript from Deepgram response without diarization.
        
        Args:
            response: Deepgram response object
            
        Returns:
            Transcribed text
        """
        try:
            # Convert response to JSON for easier processing
            response_json = response.to_json()
            
            # Parse the JSON string
            import json
            response_data = json.loads(response_json)
            
            # Extract basic transcription
            transcript = ""
            if isinstance(response_data, dict) and "results" in response_data:
                results = response_data["results"]
                if isinstance(results, dict) and "channels" in results:
                    channels = results["channels"]
                    if channels and isinstance(channels, list) and len(channels) > 0:
                        channel = channels[0]
                        if isinstance(channel, dict) and "alternatives" in channel:
                            alternatives = channel["alternatives"]
                            if alternatives and isinstance(alternatives, list) and len(alternatives) > 0:
                                alternative = alternatives[0]
                                if isinstance(alternative, dict) and "transcript" in alternative:
                                    transcript = alternative["transcript"]
            
            if not transcript.strip():
                logger.warning("Deepgram returned empty transcript")
                return "[TRANSCRIPTION UNAVAILABLE] Deepgram returned empty transcript"
            
            return transcript.strip()
            
        except Exception as e:
            logger.error(f"Error extracting transcript from Deepgram response: {str(e)}")
            return f"[TRANSCRIPTION ERROR] Failed to extract transcript: {str(e)}"

    def _process_deepgram_response(self, response) -> Dict[str, Any]:
        """
        Process Deepgram response to extract all analysis results.
        
        Args:
            response: Deepgram response object
            
        Returns:
            Dictionary with processed analysis results
        """
        try:
            # Convert response to JSON for easier processing
            response_json = response.to_json()
            logger.info(f"Deepgram response structure: {type(response_json)}")
            
            # Parse the JSON string
            import json
            response_data = json.loads(response_json)
            
            # Extract basic transcription
            transcript = ""
            if isinstance(response_data, dict) and "results" in response_data:
                results = response_data["results"]
                if isinstance(results, dict) and "channels" in results:
                    channels = results["channels"]
                    if channels and isinstance(channels, list) and len(channels) > 0:
                        channel = channels[0]
                        if isinstance(channel, dict) and "alternatives" in channel:
                            alternatives = channel["alternatives"]
                            if alternatives and isinstance(alternatives, list) and len(alternatives) > 0:
                                transcript = alternatives[0].get("transcript", "")
            
            # Extract speaker diarization
            speakers = self._extract_speaker_diarization(response_data)
            
            # Extract summarization
            summary = self._extract_summary(response_data)
            
            # Extract topics
            topics = self._extract_topics(response_data)
            
            # Extract intents
            intents = self._extract_intents(response_data)
            
            # Extract entities
            entities = self._extract_entities(response_data)
            
            # Extract sentiment analysis
            sentiment = self._extract_sentiment(response_data)
            
            # Extract paragraphs
            paragraphs = self._extract_paragraphs(response_data)
            
            # Extract metadata
            metadata = self._extract_metadata(response_data)
            
            return {
                "transcript": transcript,
                "speakers": speakers,
                "summary": summary,
                "topics": topics,
                "intents": intents,
                "entities": entities,
                "sentiment": sentiment,
                "paragraphs": paragraphs,
                "metadata": metadata,
                "raw_response": response_data
            }
            
        except Exception as e:
            logger.error(f"Error processing Deepgram response: {str(e)}")
            import traceback
            logger.error(f"Traceback: {traceback.format_exc()}")
            return {
                "transcript": "",
                "speakers": [],
                "summary": None,
                "topics": [],
                "intents": [],
                "entities": [],
                "sentiment": None,
                "paragraphs": [],
                "metadata": {},
                "error": str(e)
            }
    
    def _extract_speaker_diarization(self, response_data: Dict) -> List[Dict[str, Any]]:
        """Extract speaker diarization information."""
        speakers = []
        
        try:
            if isinstance(response_data, dict) and "results" in response_data:
                results = response_data["results"]
                if isinstance(results, dict) and "utterances" in results:
                    utterances = results["utterances"]
                    if isinstance(utterances, list):
                        for utterance in utterances:
                            if isinstance(utterance, dict):
                                speakers.append({
                                    "speaker": utterance.get("speaker", 0),
                                    "start": utterance.get("start", 0),
                                    "end": utterance.get("end", 0),
                                    "text": utterance.get("text", ""),
                                    "confidence": utterance.get("confidence", 0)
                                })
        except Exception as e:
            logger.warning(f"Error extracting speaker diarization: {e}")
        
        return speakers
    
    def _extract_summary(self, response_data: Dict) -> Optional[Dict[str, Any]]:
        """Extract summarization results."""
        try:
            if isinstance(response_data, dict) and "results" in response_data:
                results = response_data["results"]
                if isinstance(results, dict) and "summary" in results:
                    return results["summary"]
        except Exception as e:
            logger.warning(f"Error extracting summary: {e}")
        
        return None
    
    def _extract_topics(self, response_data: Dict) -> List[Dict[str, Any]]:
        """Extract topic detection results."""
        topics = []
        
        try:
            if isinstance(response_data, dict) and "results" in response_data:
                results = response_data["results"]
                if isinstance(results, dict) and "topics" in results:
                    topics_data = results["topics"]
                    if isinstance(topics_data, dict) and "segments" in topics_data:
                        segments = topics_data["segments"]
                        if isinstance(segments, list):
                            for segment in segments:
                                if isinstance(segment, dict):
                                    topics.append({
                                        "topic": segment.get("topic", ""),
                                        "confidence": segment.get("confidence", 0),
                                        "text": segment.get("text", "")
                                    })
        except Exception as e:
            logger.warning(f"Error extracting topics: {e}")
        
        return topics
    
    def _extract_intents(self, response_data: Dict) -> List[Dict[str, Any]]:
        """Extract intent recognition results."""
        intents = []
        
        try:
            if isinstance(response_data, dict) and "results" in response_data:
                results = response_data["results"]
                if isinstance(results, dict) and "intents" in results:
                    intents_data = results["intents"]
                    if isinstance(intents_data, dict) and "segments" in intents_data:
                        segments = intents_data["segments"]
                        if isinstance(segments, list):
                            for segment in segments:
                                if isinstance(segment, dict) and "intents" in segment:
                                    segment_intents = segment["intents"]
                                    if isinstance(segment_intents, list):
                                        for intent_item in segment_intents:
                                            if isinstance(intent_item, dict):
                                                intents.append({
                                                    "intent": intent_item.get("intent", ""),
                                                    "confidence": intent_item.get("confidence_score", 0),
                                                    "text": segment.get("text", "")
                                                })
        except Exception as e:
            logger.warning(f"Error extracting intents: {e}")
        
        return intents
    
    def _extract_entities(self, response_data: Dict) -> List[Dict[str, Any]]:
        """Extract entity detection results."""
        entities = []
        
        try:
            if "results" in response_data and "entities" in response_data["results"]:
                entities_data = response_data["results"]["entities"]
                for entity in entities_data:
                    entities.append({
                        "entity": entity.get("entity", ""),
                        "type": entity.get("type", ""),
                        "confidence": entity.get("confidence", 0),
                        "text": entity.get("text", "")
                    })
        except Exception as e:
            logger.warning(f"Error extracting entities: {e}")
        
        return entities
    
    def _extract_sentiment(self, response_data: Dict) -> Optional[Dict[str, Any]]:
        """Extract sentiment analysis results."""
        try:
            if isinstance(response_data, dict) and "results" in response_data:
                results = response_data["results"]
                if isinstance(results, dict) and "sentiments" in results:
                    return results["sentiments"]
        except Exception as e:
            logger.warning(f"Error extracting sentiment: {e}")
        
        return None
    
    def _extract_paragraphs(self, response_data: Dict) -> List[Dict[str, Any]]:
        """Extract paragraph detection results."""
        paragraphs = []
        
        try:
            if "results" in response_data and "paragraphs" in response_data["results"]:
                paragraphs_data = response_data["results"]["paragraphs"]
                for paragraph in paragraphs_data:
                    paragraphs.append({
                        "text": paragraph.get("text", ""),
                        "start": paragraph.get("start", 0),
                        "end": paragraph.get("end", 0),
                        "speaker": paragraph.get("speaker", 0)
                    })
        except Exception as e:
            logger.warning(f"Error extracting paragraphs: {e}")
        
        return paragraphs
    
    def _extract_metadata(self, response_data: Dict) -> Dict[str, Any]:
        """Extract metadata from the response."""
        metadata = {}
        
        try:
            if "metadata" in response_data:
                metadata = response_data["metadata"]
        except Exception as e:
            logger.warning(f"Error extracting metadata: {e}")
        
        return metadata
    
    async def _fallback_analysis(self, file_path: str) -> Dict[str, Any]:
        """
        Fallback analysis when Deepgram is not available.
        
        Args:
            file_path: Path to the audio file
            
        Returns:
            Basic analysis results
        """
        logger.warning("Using fallback analysis method")
        
        try:
            # Get basic file information
            file_size = os.path.getsize(file_path)
            file_name = os.path.basename(file_path)
            
            return {
                "transcript": f"[FALLBACK ANALYSIS] Audio file processed: {file_name} ({file_size} bytes). Deepgram service is not available. Please configure your Deepgram API key to get intelligent analysis.",
                "speakers": [],
                "summary": None,
                "topics": [],
                "intents": [],
                "entities": [],
                "sentiment": None,
                "paragraphs": [],
                "metadata": {
                    "file_name": file_name,
                    "file_size": file_size,
                    "analysis_type": "fallback"
                },
                "error": "Deepgram service not available"
            }
            
        except Exception as e:
            logger.error(f"Fallback analysis failed: {str(e)}")
            return {
                "transcript": f"[ERROR] Unable to process audio file: {str(e)}",
                "speakers": [],
                "summary": None,
                "topics": [],
                "intents": [],
                "entities": [],
                "sentiment": None,
                "paragraphs": [],
                "metadata": {},
                "error": str(e)
            }
    
    def is_deepgram_available(self) -> bool:
        """Check if Deepgram service is available."""
        return self.client is not None
    
    async def get_supported_formats(self) -> List[str]:
        """Get list of supported audio formats."""
        return [".mp3", ".wav", ".m4a", ".flac", ".ogg", ".aac", ".webm"]
    
    def format_transcript_with_speakers(self, speakers: List[Dict[str, Any]]) -> str:
        """
        Format speaker diarization into a readable transcript.
        
        Args:
            speakers: List of speaker segments
            
        Returns:
            Formatted transcript with speaker labels
        """
        if not speakers:
            return ""
        
        formatted_parts = []
        for segment in speakers:
            speaker_num = segment.get("speaker", 0)
            text = segment.get("text", "").strip()
            
            if text:
                # Use descriptive speaker names
                if speaker_num == 0:
                    speaker_name = "Sales Agent"
                elif speaker_num == 1:
                    speaker_name = "Customer"
                else:
                    speaker_name = f"Speaker {speaker_num + 1}"
                
                formatted_parts.append(f"{speaker_name}: {text}")
        
        return "\n\n".join(formatted_parts)
    
    def _analyze_monologue(self, response) -> Dict[str, Any]:
        """
        Advanced monologue detection using Deepgram's diarization features.
        
        Implements the robust algorithm:
        1. Extract unique speakers from utterances
        2. Calculate talk time per speaker
        3. Compute dominant share and turns per minute
        4. Apply heuristics for monologue detection
        
        Args:
            response: Deepgram response object
            
        Returns:
            Dictionary with monologue analysis results
        """
        try:
            # Convert response to JSON for easier processing
            response_json = response.to_json()
            response_data = json.loads(response_json)
            
            # Extract utterances and words for analysis
            utterances = []
            words = []
            
            if isinstance(response_data, dict) and "results" in response_data:
                results = response_data["results"]
                
                # Extract utterances
                if isinstance(results, dict) and "utterances" in results:
                    utterances = results["utterances"] or []
                
                # Extract words with speaker information
                if isinstance(results, dict) and "channels" in results:
                    channels = results["channels"]
                    if channels and isinstance(channels, list) and len(channels) > 0:
                        channel = channels[0]
                        if isinstance(channel, dict) and "words" in channel:
                            words = channel["words"] or []
            
            # Step 1: Compute unique speakers
            unique_speakers = set()
            speaker_talk_time = {}
            total_talk_time = 0
            turns = 0
            previous_speaker = None
            
            # Analyze utterances for speaker changes and talk time
            for utterance in utterances:
                if isinstance(utterance, dict):
                    speaker = utterance.get("speaker", 0)
                    start = utterance.get("start", 0)
                    end = utterance.get("end", 0)
                    duration = end - start
                    
                    unique_speakers.add(speaker)
                    
                    if speaker not in speaker_talk_time:
                        speaker_talk_time[speaker] = 0
                    speaker_talk_time[speaker] += duration
                    total_talk_time += duration
                    
                    # Count turns (speaker changes)
                    if previous_speaker is not None and previous_speaker != speaker:
                        turns += 1
                    previous_speaker = speaker
            
            # Step 2: Calculate metrics
            unique_speaker_count = len(unique_speakers)
            dominant_share = 0
            if total_talk_time > 0:
                max_talk_time = max(speaker_talk_time.values()) if speaker_talk_time else 0
                dominant_share = max_talk_time / total_talk_time
            
            # Calculate turns per minute
            total_duration = 0
            if utterances:
                total_duration = max(utterance.get("end", 0) for utterance in utterances if isinstance(utterance, dict))
            turns_per_minute = (turns / (total_duration / 60)) if total_duration > 0 else 0
            
            # Step 3: Apply monologue detection heuristics
            is_monologue = False
            confidence = 0.0
            reason = ""
            
            if unique_speaker_count == 1:
                is_monologue = True
                confidence = 1.0
                reason = "Single speaker detected"
            elif dominant_share >= 0.90 and turns_per_minute < 3:
                is_monologue = True
                confidence = 0.95
                reason = f"Dominant speaker has {dominant_share:.1%} of talk time with {turns_per_minute:.1f} turns/min"
            elif dominant_share >= 0.95:
                is_monologue = True
                confidence = 0.98
                reason = f"Extremely dominant speaker with {dominant_share:.1%} of talk time"
            else:
                is_monologue = False
                confidence = 1.0 - dominant_share
                reason = f"Multiple active speakers: {unique_speaker_count} speakers, dominant share {dominant_share:.1%}"
            
            # Step 4: Edge-case hygiene
            # Filter out short interjections (< 500ms) for more accurate turn counting
            filtered_turns = 0
            for utterance in utterances:
                if isinstance(utterance, dict):
                    duration = utterance.get("end", 0) - utterance.get("start", 0)
                    if duration >= 0.5:  # 500ms threshold
                        filtered_turns += 1
            
            # Adjust confidence based on filtered turns
            if filtered_turns < turns * 0.5:  # Many short utterances filtered out
                confidence = min(confidence + 0.1, 1.0)
                reason += f" (filtered {turns - filtered_turns} short interjections)"
            
            return {
                "is_monologue": is_monologue,
                "confidence": confidence,
                "reason": reason,
                "unique_speakers": unique_speaker_count,
                "dominant_share": dominant_share,
                "turns_per_minute": turns_per_minute,
                "total_talk_time": total_talk_time,
                "speaker_talk_time": speaker_talk_time,
                "filtered_turns": filtered_turns,
                "total_turns": turns
            }
            
        except Exception as e:
            logger.error(f"Error in monologue analysis: {str(e)}")
            return {
                "is_monologue": False,
                "confidence": 0.0,
                "reason": f"Analysis failed: {str(e)}",
                "unique_speakers": 0,
                "dominant_share": 0,
                "turns_per_minute": 0,
                "total_talk_time": 0,
                "speaker_talk_time": {},
                "filtered_turns": 0,
                "total_turns": 0
            }
