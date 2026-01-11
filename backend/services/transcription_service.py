"""
Transcription service using Google Cloud Speech-to-Text API.
"""

import os
import asyncio
from typing import Optional
from loguru import logger

try:
    from google.cloud import speech
    from google.auth import default
    import librosa
    from pydub import AudioSegment
    GCS_SPEECH_AVAILABLE = True
except ImportError:
    logger.warning("Google Cloud Speech or audio processing libraries not available")
    GCS_SPEECH_AVAILABLE = False

from backend.core.config import settings


class TranscriptionService:
    """Service for transcribing audio files using Google Cloud Speech-to-Text."""
    
    def __init__(self):
        self.client = None
        
        if GCS_SPEECH_AVAILABLE:
            try:
                # Set up Google Cloud credentials
                if settings.google_application_credentials and os.path.exists(settings.google_application_credentials):
                    os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = settings.google_application_credentials
                    
                    # Read project ID from service account key
                    import json
                    with open(settings.google_application_credentials, 'r') as f:
                        sa_key = json.load(f)
                    project_id = sa_key.get('project_id')
                    
                    # Set the project ID in environment
                    if project_id:
                        os.environ["GOOGLE_CLOUD_PROJECT"] = project_id
                        self.project_id = project_id
                    else:
                        # Fallback to settings or environment
                        self.project_id = settings.google_cloud_project or os.getenv("GOOGLE_CLOUD_PROJECT")
                        if self.project_id:
                            os.environ["GOOGLE_CLOUD_PROJECT"] = self.project_id
                else:
                    # Use project from settings or environment
                    self.project_id = settings.google_cloud_project or os.getenv("GOOGLE_CLOUD_PROJECT")
                    if self.project_id:
                        os.environ["GOOGLE_CLOUD_PROJECT"] = self.project_id
                
                if not self.project_id:
                    raise ValueError("Google Cloud Project ID not found in service account key, settings, or environment")
                
                # Initialize Speech-to-Text client
                self.client = speech.SpeechClient()
                
                logger.info(f"Google Cloud Speech-to-Text client initialized for project: {self.project_id}")
                
            except Exception as e:
                logger.error(f"Failed to initialize Speech-to-Text client: {str(e)}")
                logger.error(f"Service account key path: {settings.google_application_credentials}")
                logger.error(f"Service account key exists: {os.path.exists(settings.google_application_credentials) if settings.google_application_credentials else False}")
                self.client = None
                self.project_id = None
    
    async def transcribe_file(self, file_path: str) -> str:
        """
        Transcribe an audio file to text without speaker diarization (flat transcript).
        
        Args:
            file_path: Path to the audio file
            
        Returns:
            Transcribed text with speaker labels
        """
        if not self.client:
            logger.warning("Speech-to-Text client not available, using fallback")
            return await self._fallback_transcription(file_path)
        
        try:
            logger.info(f"Starting transcription for file: {file_path}")
            
            # Preprocess audio file
            processed_audio_path = await self._preprocess_audio(file_path)
            
            # Check file size to determine which API to use
            file_size = os.path.getsize(processed_audio_path)
            max_sync_size = 10 * 1024 * 1024  # 10MB limit for synchronous API
            
            if file_size > max_sync_size:
                logger.info(f"File size ({file_size} bytes) exceeds sync limit, using async API with GCS")
                return await self._transcribe_large_file(processed_audio_path)
            
            # Read the audio file for synchronous processing
            with open(processed_audio_path, "rb") as audio_file:
                content = audio_file.read()
            
            # Configure recognition
            audio = speech.RecognitionAudio(content=content)
            config = speech.RecognitionConfig(
                encoding=speech.RecognitionConfig.AudioEncoding.LINEAR16,
                sample_rate_hertz=16000,
                language_code="en-US",
                enable_automatic_punctuation=True,
                # Diarization disabled to avoid duplicated speaker content
                model="phone_call",  # Optimized for phone calls
                use_enhanced=True,  # Use enhanced model if available
            )
            
            # Perform transcription
            operation = self.client.long_running_recognize(config=config, audio=audio)
            logger.info("Waiting for transcription to complete...")
            
            # Calculate timeout based on file size (1 minute per 10MB, minimum 3 minutes, maximum 30 minutes)
            file_size_mb = os.path.getsize(file_path) / (1024 * 1024)
            timeout_minutes = max(3, min(30, int(file_size_mb / 10) + 3))
            timeout_seconds = timeout_minutes * 60
            
            logger.info(f"File size: {file_size_mb:.1f}MB, using timeout: {timeout_minutes} minutes")
            
            # Wait for the operation to complete with dynamic timeout
            response = await asyncio.to_thread(operation.result, timeout=timeout_seconds)
            
            # Extract flat transcript (no diarization)
            transcript = self._extract_plain_transcript(response)
            
            # Clean up processed audio file if it's different from original
            if processed_audio_path != file_path and os.path.exists(processed_audio_path):
                os.remove(processed_audio_path)
            
            if not transcript.strip():
                raise ValueError("Transcription resulted in empty text")
            
            logger.info(f"Transcription completed successfully. Length: {len(transcript)} characters")
            return transcript.strip()
            
        except Exception as e:
            logger.error(f"Error during transcription: {str(e)}")
            # Try fallback transcription
            return await self._fallback_transcription(file_path)
    
    async def _preprocess_audio(self, file_path: str) -> str:
        """
        Preprocess audio file for optimal transcription.
        
        Args:
            file_path: Path to the original audio file
            
        Returns:
            Path to the preprocessed audio file
        """
        try:
            # Get file extension
            file_ext = os.path.splitext(file_path)[1].lower()
            
            # If already WAV with correct format, return as-is
            if file_ext == ".wav":
                try:
                    # Check if it's already in the correct format
                    audio = AudioSegment.from_wav(file_path)
                    if audio.frame_rate == 16000 and audio.channels == 1:
                        return file_path
                except:
                    pass
            
            # Convert to WAV format with correct specifications
            logger.info(f"Converting audio file to WAV format: {file_path}")
            
            # Load audio file with better error handling
            try:
                if file_ext == ".mp3":
                    audio = AudioSegment.from_mp3(file_path)
                elif file_ext == ".m4a":
                    audio = AudioSegment.from_file(file_path, format="m4a")
                elif file_ext == ".flac":
                    audio = AudioSegment.from_file(file_path, format="flac")
                elif file_ext == ".ogg":
                    audio = AudioSegment.from_ogg(file_path)
                elif file_ext == ".aac":
                    audio = AudioSegment.from_file(file_path, format="aac")
                else:
                    # Try to load as generic audio file
                    audio = AudioSegment.from_file(file_path)
            except Exception as load_error:
                logger.error(f"Failed to load audio file {file_path}: {load_error}")
                # Try alternative loading methods for problematic files
                try:
                    # Try loading without specifying format
                    audio = AudioSegment.from_file(file_path)
                    logger.info(f"Successfully loaded audio file using generic method")
                except Exception as generic_error:
                    logger.error(f"All audio loading methods failed for {file_path}: {generic_error}")
                    # Return original file if all loading methods fail
                    return file_path
            
            # Convert to mono, 16kHz, 16-bit with optimized settings
            audio = audio.set_channels(1)  # Mono
            audio = audio.set_frame_rate(16000)  # 16kHz
            audio = audio.set_sample_width(2)  # 16-bit
            
            # Optimize for faster processing - reduce quality slightly for speed
            if len(audio) > 300000:  # If longer than 5 minutes
                # Compress longer audio files for faster processing
                audio = audio.normalize()  # Normalize volume
                # Apply light compression to reduce file size
                audio = audio.apply_gain(-3)  # Reduce volume slightly
            
            # Create output path
            base_name = os.path.splitext(os.path.basename(file_path))[0]
            output_path = os.path.join(os.path.dirname(file_path), f"{base_name}_processed.wav")
            
            # Export as WAV
            audio.export(output_path, format="wav")
            
            logger.info(f"Audio preprocessing completed: {output_path}")
            return output_path
            
        except Exception as e:
            logger.error(f"Error preprocessing audio: {str(e)}")
            # Try one more time with a more basic approach
            try:
                logger.info("Attempting basic audio format conversion as fallback")
                # Use ffmpeg-style conversion through pydub if available
                audio = AudioSegment.from_file(file_path)
                
                # Basic conversion without specific format constraints
                audio = audio.set_channels(1)  # Mono
                
                # Create output path
                base_name = os.path.splitext(os.path.basename(file_path))[0]
                output_path = os.path.join(os.path.dirname(file_path), f"{base_name}_basic_processed.wav")
                
                # Export as WAV with basic settings
                audio.export(output_path, format="wav")
                
                logger.info(f"Basic audio preprocessing completed: {output_path}")
                return output_path
                
            except Exception as fallback_error:
                logger.error(f"Basic audio preprocessing also failed: {fallback_error}")
                # Return original file if all preprocessing attempts fail
                logger.info(f"Using original file without preprocessing: {file_path}")
                return file_path
    
    async def _transcribe_large_file(self, file_path: str) -> str:
        """
        Transcribe large audio files using Google Cloud Storage and async API.
        
        Args:
            file_path: Path to the audio file
            
        Returns:
            Transcribed text
        """
        try:
            from google.cloud import storage
            
            # Initialize GCS client with explicit project
            storage_client = storage.Client(project=self.project_id)
            bucket_name = settings.gcs_bucket_name
            
            if not bucket_name:
                logger.error("GCS bucket name not configured for large file transcription")
                return await self._fallback_transcription(file_path)
            
            # Generate unique blob name
            import uuid
            blob_name = f"transcription/{uuid.uuid4()}.wav"
            
            # Upload file to GCS
            bucket = storage_client.bucket(bucket_name)
            blob = bucket.blob(blob_name)
            
            logger.info(f"Uploading file to GCS: gs://{bucket_name}/{blob_name}")
            blob.upload_from_filename(file_path)
            
            # Configure recognition for async processing
            audio = speech.RecognitionAudio(uri=f"gs://{bucket_name}/{blob_name}")
            config = speech.RecognitionConfig(
                encoding=speech.RecognitionConfig.AudioEncoding.LINEAR16,
                sample_rate_hertz=16000,
                language_code="en-US",
                enable_automatic_punctuation=True,
                # Diarization disabled to avoid duplicated speaker content
                model="phone_call",
                use_enhanced=True,
            )
            
            # Start async operation
            operation = self.client.long_running_recognize(config=config, audio=audio)
            logger.info("Started async transcription operation, waiting for completion...")
            
            # Calculate timeout based on file size (1 minute per 10MB, minimum 5 minutes, maximum 30 minutes)
            file_size_mb = os.path.getsize(file_path) / (1024 * 1024)
            timeout_minutes = max(5, min(30, int(file_size_mb / 10) + 5))
            timeout_seconds = timeout_minutes * 60
            
            logger.info(f"File size: {file_size_mb:.1f}MB, using timeout: {timeout_minutes} minutes")
            
            # Wait for completion with dynamic timeout
            response = await asyncio.to_thread(operation.result, timeout=timeout_seconds)
            
            # Extract flat transcript (no diarization)
            transcript = self._extract_plain_transcript(response)
            
            # Clean up GCS file
            try:
                blob.delete()
                logger.info(f"Cleaned up GCS file: gs://{bucket_name}/{blob_name}")
            except Exception as e:
                logger.warning(f"Failed to clean up GCS file: {e}")
            
            if not transcript.strip():
                raise ValueError("Transcription resulted in empty text")
            
            logger.info(f"Large file transcription completed successfully. Length: {len(transcript)} characters")
            return transcript.strip()
            
        except Exception as e:
            logger.error(f"Error during large file transcription: {str(e)}")
            return await self._fallback_transcription(file_path)
    
    def _extract_plain_transcript(self, response) -> str:
        """Extracts a plain concatenated transcript from Google STT response (no speaker labels)."""
        try:
            parts = []
            for result in response.results:
                if result.alternatives:
                    transcript = result.alternatives[0].transcript or ""
                    if transcript:
                        parts.append(transcript.strip())
            text = " ".join(parts).strip()
            return text
        except Exception as e:
            logger.warning(f"Failed to extract plain transcript: {e}")
            return ""
    def _process_transcription_with_speakers(self, response) -> str:
        """
        Legacy diarization-based formatter (unused when diarization disabled). Kept for reference.
        
        Args:
            response: Google Cloud Speech-to-Text response object
            
        Returns:
            Formatted transcript with speaker labels
        """
        try:
            # Create a list to store speaker segments
            speaker_segments = []
            
            # Process each result
            processed_transcripts = set()  # Track processed transcripts to avoid duplicates
            for result in response.results:
                if not result.alternatives:
                    continue
                    
                alternative = result.alternatives[0]
                transcript = alternative.transcript.strip()
                
                # Skip if we've already processed this exact transcript
                if transcript in processed_transcripts:
                    continue
                processed_transcripts.add(transcript)
                
                # Check if we have speaker diarization info
                if hasattr(alternative, 'words') and alternative.words:
                    # Group words by speaker
                    current_speaker = None
                    current_text = []
                    
                    for word_info in alternative.words:
                        # Get speaker tag if available
                        speaker_tag = getattr(word_info, 'speaker_tag', None)
                        
                        if speaker_tag is not None:
                            # If speaker changed, save previous segment
                            if current_speaker is not None and current_speaker != speaker_tag:
                                if current_text:
                                    speaker_segments.append({
                                        'speaker': current_speaker,
                                        'text': ' '.join(current_text).strip()
                                    })
                                    current_text = []
                            
                            current_speaker = speaker_tag
                            current_text.append(word_info.word)
                        else:
                            # No speaker info, assign to current speaker or default
                            if current_speaker is not None:
                                current_text.append(word_info.word)
                            else:
                                # If no current speaker, start with speaker 0
                                current_speaker = 0
                                current_text = [word_info.word]
                    
                    # Add the last segment
                    if current_speaker is not None and current_text:
                        speaker_segments.append({
                            'speaker': current_speaker,
                            'text': ' '.join(current_text).strip()
                        })
                else:
                    # No speaker diarization available, use the full transcript
                    speaker_segments.append({
                        'speaker': 'Speaker 1',
                        'text': transcript
                    })
            
            # Log speaker diarization info for debugging
            logger.info(f"Found {len(speaker_segments)} speaker segments")
            for i, segment in enumerate(speaker_segments[:5]):  # Log first 5 segments
                logger.info(f"Segment {i}: Speaker {segment['speaker']} - {segment['text'][:50]}...")
            
            # Apply intelligent speaker mapping and filtering
            speaker_segments = self._intelligent_speaker_mapping(speaker_segments)
            
            # If we still have duplicate content, try content-based splitting
            if self._has_duplicate_content(speaker_segments):
                logger.info("Detected duplicate content, applying content-based speaker splitting")
                speaker_segments = self._content_based_speaker_splitting(speaker_segments)
            
            # Remove duplicate content within each speaker's segments
            speaker_segments = self._remove_duplicate_segments(speaker_segments)
            
            # Format the transcript with speaker labels
            if speaker_segments:
                formatted_parts = []
                for segment in speaker_segments:
                    if segment['text'].strip():
                        # Use more descriptive speaker names for sales conversations
                        speaker_tag = segment['speaker']
                        if isinstance(speaker_tag, int):
                            if speaker_tag == 0:
                                speaker_name = "Sales Agent"
                            elif speaker_tag == 1:
                                speaker_name = "Customer"
                            else:
                                speaker_name = f"Speaker {speaker_tag + 1}"
                        else:
                            speaker_name = str(speaker_tag)
                        formatted_parts.append(f"{speaker_name}: {segment['text']}")
                
                return "\n\n".join(formatted_parts)
            else:
                # Fallback to simple transcript
                transcript_parts = []
                for result in response.results:
                    if result.alternatives:
                        transcript_parts.append(result.alternatives[0].transcript)
                return " ".join(transcript_parts)
                
        except Exception as e:
            logger.warning(f"Error processing speaker diarization: {e}")
            # Fallback to simple transcript
            transcript_parts = []
            for result in response.results:
                if result.alternatives:
                    transcript_parts.append(result.alternatives[0].transcript)
            return " ".join(transcript_parts)

    def _intelligent_speaker_mapping(self, speaker_segments):
        """
        Apply intelligent speaker mapping to reduce false speaker detections.
        
        Args:
            speaker_segments: List of speaker segments
            
        Returns:
            Filtered and mapped speaker segments
        """
        if not speaker_segments:
            return speaker_segments
        
        # Count speaker occurrences and text lengths
        speaker_stats = {}
        for segment in speaker_segments:
            speaker = segment['speaker']
            text_length = len(segment['text'])
            
            if speaker not in speaker_stats:
                speaker_stats[speaker] = {'count': 0, 'total_length': 0, 'segments': []}
            
            speaker_stats[speaker]['count'] += 1
            speaker_stats[speaker]['total_length'] += text_length
            speaker_stats[speaker]['segments'].append(segment)
        
        # Identify main speakers (those with significant content)
        main_speakers = []
        for speaker, stats in speaker_stats.items():
            # Consider a speaker "main" if they have substantial content
            if stats['total_length'] > 50 or stats['count'] > 2:  # At least 50 chars or 3+ segments
                main_speakers.append(speaker)
        
        # Sort main speakers by total content length
        main_speakers.sort(key=lambda s: speaker_stats[s]['total_length'], reverse=True)
        
        # Only apply mapping if we have more than 2 speakers or very short segments
        # If we have 2 or fewer speakers with good content, keep them as-is
        if len(speaker_stats) <= 2 and all(stats['total_length'] > 100 for stats in speaker_stats.values()):
            # Keep original speakers if they have substantial content
            filtered_segments = []
            for segment in speaker_segments:
                text = segment['text'].strip()
                
                # Skip very short segments (likely noise or music)
                if len(text) < 10:  # Less than 10 characters
                    continue
                
                # Skip segments that are mostly non-alphabetic (likely music/effects)
                alpha_ratio = sum(1 for c in text if c.isalpha()) / len(text) if text else 0
                if alpha_ratio < 0.6:  # Less than 60% alphabetic characters
                    continue
                
                filtered_segments.append(segment)
            
            return filtered_segments
        
        # Create speaker mapping: map all speakers to the main speakers
        speaker_mapping = {}
        for i, speaker in enumerate(main_speakers):
            if i < 2:  # Keep first two main speakers as Sales Agent and Customer
                speaker_mapping[speaker] = i
            else:
                # Map additional speakers to the most similar main speaker
                speaker_mapping[speaker] = 0  # Default to Sales Agent
        
        # Apply mapping and filter out very short segments
        filtered_segments = []
        for segment in speaker_segments:
            original_speaker = segment['speaker']
            text = segment['text'].strip()
            
            # Skip very short segments (likely noise or music)
            if len(text) < 10:  # Less than 10 characters
                continue
            
            # Skip segments that are mostly non-alphabetic (likely music/effects)
            alpha_ratio = sum(1 for c in text if c.isalpha()) / len(text) if text else 0
            if alpha_ratio < 0.6:  # Less than 60% alphabetic characters
                continue
            
            # Map speaker to main speaker
            if original_speaker in speaker_mapping:
                segment['speaker'] = speaker_mapping[original_speaker]
                filtered_segments.append(segment)
            else:
                # If speaker not in mapping, assign to most common speaker
                if main_speakers:
                    segment['speaker'] = speaker_mapping[main_speakers[0]]
                    filtered_segments.append(segment)
        
        return filtered_segments

    def _has_duplicate_content(self, speaker_segments):
        """
        Check if speaker segments contain duplicate content.
        
        Args:
            speaker_segments: List of speaker segments
            
        Returns:
            True if duplicate content is detected
        """
        if len(speaker_segments) < 2:
            return False
        
        # Check if any two segments have very similar content
        for i in range(len(speaker_segments)):
            for j in range(i + 1, len(speaker_segments)):
                text1 = speaker_segments[i]['text'].strip().lower()
                text2 = speaker_segments[j]['text'].strip().lower()
                
                # If texts are very similar (90%+ match), consider it duplicate
                if len(text1) > 50 and len(text2) > 50:
                    # Simple similarity check
                    words1 = set(text1.split())
                    words2 = set(text2.split())
                    if len(words1) > 0 and len(words2) > 0:
                        similarity = len(words1.intersection(words2)) / len(words1.union(words2))
                        if similarity > 0.9:  # 90% similarity
                            return True
        
        return False

    def _content_based_speaker_splitting(self, speaker_segments):
        """
        Split conversation based on content patterns when speaker diarization fails.
        
        Args:
            speaker_segments: List of speaker segments with potential duplicates
            
        Returns:
            Properly split speaker segments
        """
        if not speaker_segments:
            return speaker_segments
        
        # Get the longest segment (likely contains the full conversation)
        longest_segment = max(speaker_segments, key=lambda s: len(s['text']))
        full_text = longest_segment['text']
        
        # If we have multiple segments with similar content, combine them first
        if len(speaker_segments) > 1:
            # Check if all segments are very similar (likely duplicates)
            all_texts = [seg['text'].strip() for seg in speaker_segments]
            if len(all_texts) > 1:
                # Find the most complete version (longest unique content)
                unique_texts = []
                for text in all_texts:
                    is_duplicate = False
                    for existing in unique_texts:
                        if len(text) > 100 and len(existing) > 100:
                            if text.lower() in existing.lower() or existing.lower() in text.lower():
                                is_duplicate = True
                                break
                            similarity = self._calculate_text_similarity(text.lower(), existing.lower())
                            if similarity > 0.8:
                                is_duplicate = True
                                break
                    if not is_duplicate:
                        unique_texts.append(text)
                
                if unique_texts:
                    # Use the longest unique text
                    full_text = max(unique_texts, key=len)
        
        # First, try to remove obvious duplicates within the text
        # Split by common sentence boundaries
        sentences = []
        for delimiter in ['. ', '! ', '? ', '\n\n']:
            if delimiter in full_text:
                sentences = full_text.split(delimiter)
                break
        
        if not sentences:
            # Fallback to simple splitting
            sentences = full_text.split('. ')
        
        # Remove duplicate sentences
        unique_sentences = []
        seen_sentences = set()
        
        for sentence in sentences:
            sentence = sentence.strip()
            if not sentence:
                continue
                
            # Normalize sentence for comparison
            normalized = sentence.lower().strip()
            
            # Skip if we've seen this sentence before
            if normalized in seen_sentences:
                continue
                
            # Skip very short sentences (likely noise)
            if len(sentence) < 10:
                continue
                
            # Skip sentences that are mostly non-alphabetic
            alpha_ratio = sum(1 for c in sentence if c.isalpha()) / len(sentence) if sentence else 0
            if alpha_ratio < 0.6:
                continue
                
            unique_sentences.append(sentence)
            seen_sentences.add(normalized)
        
        if len(unique_sentences) < 4:
            # If too few unique sentences, return as single speaker
            return [{'speaker': 0, 'text': ' '.join(unique_sentences)}]
        
        # Split into two speakers based on content patterns
        speaker_0_text = []
        speaker_1_text = []
        
        # Look for conversation patterns
        for i, sentence in enumerate(unique_sentences):
            # Check for question patterns (likely customer)
            is_question = any(word in sentence.lower() for word in ['?', 'how', 'what', 'when', 'where', 'why', 'can you', 'do you', 'would you'])
            
            # Check for greeting patterns (likely sales agent)
            is_greeting = any(word in sentence.lower() for word in ['hello', 'hi', 'welcome', 'thank you', 'thanks', 'good morning', 'good afternoon'])
            
            # Check for sales language (likely sales agent)
            is_sales_language = any(word in sentence.lower() for word in ['we offer', 'our product', 'our service', 'let me', 'i can', 'i will', 'we have'])
            
            # Assign to speaker based on content patterns
            if is_question and not is_sales_language:
                speaker_1_text.append(sentence)  # Customer
            elif is_greeting or is_sales_language:
                speaker_0_text.append(sentence)  # Sales Agent
            else:
                # Alternate based on position
                if i % 2 == 0:
                    speaker_0_text.append(sentence)
                else:
                    speaker_1_text.append(sentence)
        
        result_segments = []
        
        if speaker_0_text:
            result_segments.append({
                'speaker': 0,
                'text': '. '.join(speaker_0_text).strip()
            })
        
        if speaker_1_text:
            result_segments.append({
                'speaker': 1,
                'text': '. '.join(speaker_1_text).strip()
            })
        
        # If we still have only one speaker, split by length
        if len(result_segments) == 1:
            text = result_segments[0]['text']
            mid_point = len(text) // 2
            # Find a good split point (end of sentence)
            split_point = text.rfind('. ', 0, mid_point)
            if split_point == -1:
                split_point = mid_point
            
            result_segments = [
                {'speaker': 0, 'text': text[:split_point].strip()},
                {'speaker': 1, 'text': text[split_point:].strip()}
            ]
        
        return result_segments

    def _remove_duplicate_segments(self, speaker_segments):
        """
        Remove duplicate content within each speaker's segments with improved deduplication.
        
        Args:
            speaker_segments: List of speaker segments
            
        Returns:
            Deduplicated speaker segments
        """
        if not speaker_segments:
            return speaker_segments
        
        # Check if all segments are from the same speaker (indicates diarization failure)
        speakers = set(segment['speaker'] for segment in speaker_segments)
        if len(speakers) == 1:
            logger.warning("All segments attributed to same speaker - likely diarization failure")
            # Use content-based splitting to create proper conversation flow
            return self._content_based_speaker_splitting(speaker_segments)
        
        # Check for massive duplication across speakers (entire transcript repeated)
        if len(speakers) == 2:
            # Get the longest segment from each speaker
            speaker_texts = {}
            for segment in speaker_segments:
                speaker = segment['speaker']
                text = segment['text'].strip()
                if speaker not in speaker_texts or len(text) > len(speaker_texts[speaker]):
                    speaker_texts[speaker] = text
            
            # Check if one speaker's text is a substantial subset of another's
            speaker_list = list(speaker_texts.keys())
            if len(speaker_list) == 2:
                text1 = speaker_texts[speaker_list[0]].lower()
                text2 = speaker_texts[speaker_list[1]].lower()
                
                # Check if one text contains the other (massive duplication)
                if len(text1) > 100 and len(text2) > 100:
                    if text1 in text2 or text2 in text1:
                        logger.warning("Detected massive duplication across speakers - using content-based splitting")
                        return self._content_based_speaker_splitting(speaker_segments)
                    
                    # Check for high similarity (90%+ match)
                    similarity = self._calculate_text_similarity(text1, text2)
                    if similarity > 0.9:
                        logger.warning("Detected high similarity across speakers - using content-based splitting")
                        return self._content_based_speaker_splitting(speaker_segments)
        
        # Group segments by speaker
        speaker_groups = {}
        for segment in speaker_segments:
            speaker = segment['speaker']
            if speaker not in speaker_groups:
                speaker_groups[speaker] = []
            speaker_groups[speaker].append(segment)
        
        # Process each speaker's segments with enhanced deduplication
        deduplicated_segments = []
        for speaker, segments in speaker_groups.items():
            if len(segments) == 1:
                # Single segment, no duplicates possible
                deduplicated_segments.append(segments[0])
            else:
                # Enhanced deduplication for multiple segments
                unique_segments = self._advanced_deduplication(segments)
                deduplicated_segments.extend(unique_segments)
        
        # Sort segments by original order (maintain conversation flow)
        deduplicated_segments.sort(key=lambda s: speaker_segments.index(s) if s in speaker_segments else 0)
        
        return deduplicated_segments
    
    def _advanced_deduplication(self, segments):
        """
        Advanced deduplication algorithm to handle various types of repetitions.
        
        Args:
            segments: List of speaker segments
            
        Returns:
            Deduplicated segments
        """
        if not segments:
            return []
        
        # Sort segments by length (longest first) to prioritize more complete content
        segments_sorted = sorted(segments, key=lambda s: len(s['text']), reverse=True)
        
        unique_segments = []
        seen_texts = set()
        
        for segment in segments_sorted:
            text = segment['text'].strip()
            text_lower = text.lower()
            
            # Skip empty segments
            if not text:
                continue
            
            # Skip if we've seen this exact text before
            if text_lower in seen_texts:
                continue
            
            # Check for various types of duplicates
            is_duplicate = False
            
            for seen_text in seen_texts:
                # Exact match
                if text_lower == seen_text:
                    is_duplicate = True
                    break
                
                # More aggressive similarity threshold for repetitions
                similarity = self._calculate_text_similarity(text_lower, seen_text)
                if similarity > 0.75:  # Lowered from 85% to 75% for more aggressive deduplication
                    is_duplicate = True
                    break
                
                # Check for repeated phrases (common in sales calls)
                if self._has_repeated_phrases(text_lower, seen_text):
                    is_duplicate = True
                    break
                
                # Check for substring containment (one text contains the other)
                if len(text_lower) > 50 and len(seen_text) > 50:
                    if text_lower in seen_text or seen_text in text_lower:
                        is_duplicate = True
                        break
            
            if not is_duplicate:
                unique_segments.append(segment)
                seen_texts.add(text_lower)
        
        return unique_segments
    
    def _calculate_text_similarity(self, text1, text2):
        """
        Calculate similarity between two texts using word overlap.
        
        Args:
            text1: First text
            text2: Second text
            
        Returns:
            Similarity score between 0 and 1
        """
        words1 = set(text1.split())
        words2 = set(text2.split())
        
        if not words1 or not words2:
            return 0.0
        
        intersection = words1.intersection(words2)
        union = words1.union(words2)
        
        return len(intersection) / len(union) if union else 0.0
    
    def _has_repeated_phrases(self, text1, text2):
        """
        Check if texts contain repeated phrases (common in sales calls).
        
        Args:
            text1: First text
            text2: Second text
            
        Returns:
            True if repeated phrases are detected
        """
        # Look for common sales call phrases that might be repeated
        common_phrases = [
            "thank you for calling",
            "how can I help you",
            "what can I do for you",
            "is there anything else",
            "have a great day",
            "thank you for your time"
        ]
        
        for phrase in common_phrases:
            if phrase in text1 and phrase in text2:
                # If both texts contain the same common phrase, check if they're too similar
                similarity = self._calculate_text_similarity(text1, text2)
                if similarity > 0.7:  # 70% similarity for common phrases
                    return True
        
        return False

    async def _fallback_transcription(self, file_path: str) -> str:
        """
        Fallback transcription method when Google Cloud Speech is not available.
        
        Args:
            file_path: Path to the audio file
            
        Returns:
            Placeholder transcript or error message
        """
        logger.warning("Using fallback transcription method")
        
        try:
            # Try to get basic audio information to validate the file
            if GCS_SPEECH_AVAILABLE:
                try:
                    audio = AudioSegment.from_file(file_path)
                    duration = len(audio) / 1000.0  # Duration in seconds
                    channels = audio.channels
                    frame_rate = audio.frame_rate
                    
                    logger.info(f"Audio file validation successful - Duration: {duration:.1f}s, Channels: {channels}, Sample Rate: {frame_rate}Hz")
                    
                    return f"[FALLBACK TRANSCRIPTION] Audio file processed successfully. " \
                           f"Duration: {duration:.1f} seconds, Channels: {channels}, Sample Rate: {frame_rate}Hz. " \
                           f"Google Cloud Speech-to-Text service is not available. Please configure your Google Cloud " \
                           f"credentials and ensure the Speech-to-Text API is enabled to get actual transcription."
                except Exception as audio_error:
                    logger.error(f"Audio file validation failed: {audio_error}")
                    # Still return a valid fallback message for analysis to proceed
                    return f"[FALLBACK TRANSCRIPTION] Audio file uploaded but could not be fully validated: {audio_error}. " \
                           f"Google Cloud Speech-to-Text service is not available. Please configure your Google Cloud " \
                           f"credentials and ensure the Speech-to-Text API is enabled to get actual transcription."
            else:
                return "[FALLBACK TRANSCRIPTION] Audio processing libraries not available. " \
                       "Please install required dependencies (google-cloud-speech, librosa, pydub) " \
                       "and configure Google Cloud credentials for transcription."
                
        except Exception as e:
            logger.error(f"Fallback transcription failed: {str(e)}")
            # Even if fallback fails, provide a message that allows analysis to continue
            return f"[FALLBACK TRANSCRIPTION] Audio file uploaded. Google Cloud Speech-to-Text service is not available. " \
                   f"Please configure your Google Cloud credentials to enable transcription. Error details: {str(e)}"
    
    def is_speech_service_available(self) -> bool:
        """Check if Google Cloud Speech-to-Text service is available."""
        return self.client is not None
    
    async def get_supported_formats(self) -> list:
        """Get list of supported audio formats."""
        return [".mp3", ".wav", ".m4a", ".flac", ".ogg", ".aac"]

