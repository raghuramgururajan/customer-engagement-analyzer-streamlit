"""
Content moderation service for filtering inappropriate content.
"""

import os
import re
import asyncio
from typing import Dict, Any, List, Optional, Tuple
from loguru import logger
import openai
from backend.core.config import settings


class ContentModerationService:
    """Service for content moderation and inappropriate content detection."""
    
    def __init__(self):
        self.openai_client = None
        if settings.openai_api_key:
            try:
                self.openai_client = openai.OpenAI(api_key=settings.openai_api_key)
                logger.info("Content moderation service initialized with OpenAI")
            except Exception as e:
                logger.error(f"Failed to initialize OpenAI client for content moderation: {str(e)}")
    
    async def analyze_audio_content(self, file_path: str) -> Dict[str, Any]:
        """
        Analyze audio content for inappropriate material.
        
        Args:
            file_path: Path to the audio file
            
        Returns:
            Dictionary with moderation results
        """
        try:
            # First, get a transcript of the audio for analysis
            transcript = await self._get_audio_transcript(file_path)
            if not transcript:
                return {
                    "is_appropriate": True,
                    "confidence": 0.0,
                    "reasons": [],
                    "warning_message": None
                }
            
            # Analyze the transcript for inappropriate content
            return await self._analyze_text_content(transcript)
            
        except Exception as e:
            logger.error(f"Error analyzing audio content: {str(e)}")
            # If analysis fails, allow the content but log the error
            return {
                "is_appropriate": True,
                "confidence": 0.0,
                "reasons": [],
                "warning_message": None,
                "error": str(e)
            }
    
    async def analyze_url_content(self, url: str) -> Dict[str, Any]:
        """
        Analyze URL for inappropriate content indicators.
        
        Args:
            url: URL to analyze
            
        Returns:
            Dictionary with moderation results
        """
        try:
            # Check for known inappropriate domains
            inappropriate_domains = [
                'pornhub.com', 'xvideos.com', 'redtube.com', 'youporn.com',
                'xhamster.com', 'tube8.com', 'beeg.com', 'tnaflix.com',
                'xtube.com', 'porn.com', 'adult.com', 'xxx.com'
            ]
            
            url_lower = url.lower()
            for domain in inappropriate_domains:
                if domain in url_lower:
                    return {
                        "is_appropriate": False,
                        "confidence": 0.95,
                        "reasons": ["Inappropriate domain detected"],
                        "warning_message": "This URL appears to contain adult content which is not allowed for business analysis."
                    }
            
            # Check for inappropriate keywords in URL
            inappropriate_keywords = [
                'porn', 'xxx', 'adult', 'sex', 'nude', 'naked', 'fetish',
                'violence', 'gore', 'blood', 'death', 'kill', 'murder',
                'fuck', 'shit', 'bitch', 'damn', 'hell', 'crap', 'ass',
                'stupid', 'idiot', 'moron', 'hate', 'angry', 'mad'
            ]
            
            for keyword in inappropriate_keywords:
                if keyword in url_lower:
                    return {
                        "is_appropriate": False,
                        "confidence": 0.8,
                        "reasons": [f"Inappropriate keyword '{keyword}' detected in URL"],
                        "warning_message": f"This URL contains potentially inappropriate content ('{keyword}') which is not suitable for business analysis."
                    }
            
            # Special handling for YouTube Shorts
            if 'youtube.com/shorts/' in url_lower or 'youtu.be/' in url_lower:
                return await self._analyze_youtube_content(url)
            
            return {
                "is_appropriate": True,
                "confidence": 0.0,
                "reasons": [],
                "warning_message": None
            }
            
        except Exception as e:
            logger.error(f"Error analyzing URL content: {str(e)}")
            return {
                "is_appropriate": True,
                "confidence": 0.0,
                "reasons": [],
                "warning_message": None,
                "error": str(e)
            }
    
    async def _get_audio_transcript(self, file_path: str) -> Optional[str]:
        """Get a quick transcript of the audio for content analysis."""
        try:
            # Use OpenAI Whisper for quick transcription for content moderation
            if not self.openai_client:
                return None
            
            # Read the audio file
            with open(file_path, "rb") as audio_file:
                audio_data = audio_file.read()
            
            # Use OpenAI Whisper for transcription
            response = await asyncio.to_thread(
                self.openai_client.audio.transcriptions.create,
                model="whisper-1",
                file=audio_file,
                language="en"  # Focus on English for content moderation
            )
            
            return response.text if response else None
            
        except Exception as e:
            logger.error(f"Error getting audio transcript for moderation: {str(e)}")
            return None
    
    async def _analyze_text_content(self, text: str) -> Dict[str, Any]:
        """
        Analyze text content for inappropriate material using AI.
        
        Args:
            text: Text content to analyze
            
        Returns:
            Dictionary with moderation results
        """
        if not self.openai_client:
            return {
                "is_appropriate": True,
                "confidence": 0.0,
                "reasons": [],
                "warning_message": None
            }
        
        # First, do a quick pattern-based check for obvious profanity
        profanity_patterns = [
            r'\b(fuck|fucking|fucked)\b',
            r'\b(shit|shitting|shitted)\b', 
            r'\b(bitch|bitches)\b',
            r'\b(damn|damned)\b',
            r'\b(hell|hells)\b',
            r'\b(crap|crappy)\b',
            r'\b(ass|asses|asshole)\b',
            r'\b(stupid|idiot|moron|dumb)\b',
            r'\b(hate|hating|hated)\b'
        ]
        
        import re
        detected_profanity = []
        for pattern in profanity_patterns:
            if re.search(pattern, text, re.IGNORECASE):
                detected_profanity.append(f"Profanity detected: {pattern}")
        
        if detected_profanity:
            return {
                "is_appropriate": False,
                "confidence": 0.9,
                "reasons": detected_profanity,
                "warning_message": "This content contains profanity or inappropriate language that is not suitable for business customer engagement analysis."
            }
        
        try:
            # Create a prompt for content moderation
            prompt = f"""
            Analyze the following text for inappropriate content that would not be suitable for a business customer engagement analysis platform.
            
            Look for:
            - Obscenity, profanity, vulgar language, or curse words (including f***, s***, b****, etc.)
            - Sexual content or explicit material
            - Violence, threats, or harmful content
            - Hate speech or discriminatory language
            - Illegal activities or content
            - Any content that would be inappropriate in a professional business setting
            - Slang, informal language, or casual speech that's not business-appropriate
            - Any language that would be considered offensive or unprofessional
            
            Be strict in your assessment - this is for business analysis and should maintain professional standards.
            
            Text to analyze:
            "{text[:2000]}"  # Limit text length for API efficiency
            
            Respond with a JSON object containing:
            - "is_appropriate": boolean (true if content is appropriate for business analysis)
            - "confidence": number between 0 and 1 (confidence in the assessment)
            - "reasons": array of strings (specific reasons if inappropriate)
            - "warning_message": string (user-friendly warning message if inappropriate)
            """
            
            response = await asyncio.to_thread(
                self.openai_client.chat.completions.create,
                model="gpt-4",
                messages=[
                    {"role": "system", "content": "You are a content moderation assistant. Analyze text for inappropriate content and respond with JSON only."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.1,
                max_tokens=500
            )
            
            # Parse the response
            content = response.choices[0].message.content.strip()
            
            # Try to extract JSON from the response
            import json
            try:
                # Look for JSON in the response
                json_match = re.search(r'\{.*\}', content, re.DOTALL)
                if json_match:
                    result = json.loads(json_match.group())
                    return result
                else:
                    # Fallback if no JSON found
                    return {
                        "is_appropriate": True,
                        "confidence": 0.0,
                        "reasons": [],
                        "warning_message": None
                    }
            except json.JSONDecodeError:
                logger.warning("Failed to parse JSON from content moderation response")
                return {
                    "is_appropriate": True,
                    "confidence": 0.0,
                    "reasons": [],
                    "warning_message": None
                }
                
        except Exception as e:
            logger.error(f"Error in AI content analysis: {str(e)}")
            return {
                "is_appropriate": True,
                "confidence": 0.0,
                "reasons": [],
                "warning_message": None,
                "error": str(e)
            }
    
    def get_inappropriate_content_warning(self, reasons: List[str]) -> str:
        """
        Generate a user-friendly warning message for inappropriate content.
        
        Args:
            reasons: List of reasons why content is inappropriate
            
        Returns:
            User-friendly warning message
        """
        if not reasons:
            return "Content appears to be inappropriate for business analysis."
        
        if len(reasons) == 1:
            return f"This content contains {reasons[0].lower()} which is not suitable for business customer engagement analysis."
        else:
            return f"This content contains multiple inappropriate elements ({', '.join(reasons)}) which are not suitable for business customer engagement analysis."
    
    async def _analyze_youtube_content(self, url: str) -> Dict[str, Any]:
        """
        Analyze YouTube content for inappropriate material.
        
        Args:
            url: YouTube URL to analyze
            
        Returns:
            Dictionary with moderation results
        """
        try:
            # For now, we'll allow YouTube Shorts but with a warning
            # In the future, we could implement actual video metadata analysis
            logger.info(f"Analyzing YouTube content: {url}")
            
            # Check if it's a YouTube Shorts URL
            if 'youtube.com/shorts/' in url.lower() or 'youtu.be/' in url.lower():
                # For YouTube Shorts, we'll be more permissive but still check for obvious issues
                # We could implement yt-dlp to get video title and description for analysis
                return {
                    "is_appropriate": True,  # Allow YouTube Shorts by default
                    "confidence": 0.5,  # Lower confidence since we're not analyzing actual content
                    "reasons": [],
                    "warning_message": None
                }
            else:
                # For regular YouTube videos, allow them
                return {
                    "is_appropriate": True,
                    "confidence": 0.7,
                    "reasons": [],
                    "warning_message": None
                }
        except Exception as e:
            logger.error(f"Error analyzing YouTube content: {str(e)}")
            return {
                "is_appropriate": True,
                "confidence": 0.0,
                "reasons": [],
                "warning_message": None,
                "error": str(e)
            }
    
    def is_content_moderation_available(self) -> bool:
        """Check if content moderation service is available."""
        return self.openai_client is not None
