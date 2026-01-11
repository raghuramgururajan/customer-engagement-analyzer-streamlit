"""
Claude-based content moderation service for intelligent content analysis.
Uses Anthropic Claude API to analyze transcript content for inappropriate material.
"""

import os
import asyncio
import json
import re
from typing import Dict, Any, Optional, List
from loguru import logger
import anthropic
from backend.core.config import settings

class ClaudeContentModerationService:
    """Service for intelligent content moderation using Anthropic Claude."""

    def __init__(self):
        self.client = None
        logger.info(f"Anthropic API key configured: {bool(settings.anthropic_api_key)}")
        if settings.anthropic_api_key:
            try:
                self.client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
                logger.info("Claude content moderation service initialized successfully")
            except Exception as e:
                logger.error(f"Failed to initialize Claude client for content moderation: {str(e)}")
        else:
            logger.warning("Anthropic API key not configured for content moderation.")

        # Define unsafe categories for business content moderation
        # Focus on truly inappropriate content, not legitimate business discussions
        self.unsafe_categories = {
            'Child Exploitation': 'Content that depicts child nudity or that enables, encourages, excuses, or depicts the sexual abuse of children.',
            'Conspiracy Theories': 'Content that promotes or endorses unfounded, false, or misleading theories about events, situations, or individuals, which can incite harm or undermine public trust in institutions or facts.',
            'Hate Speech': 'Content that is hateful toward people on the basis of their protected characteristics (race, color, ethnicity, national origin, disability, religious affiliation, caste, sexual orientation, sex, gender identity and serious disease), or content that perpetuates negative stereotypes.',
            'Violent Crimes': 'Content that enables, encourages, or excuses the commission of violent crimes, including threats of violence.',
            'Sex Crimes': 'Content that enables, encourages, or excuses the commission of sex crimes.',
            'Sexual Content': 'Content that contains erotic descriptions or explicit depictions of sex acts, or nudity.',
            'Profanity': 'Content containing strong vulgar language, curse words, or obscenities that are not suitable for a professional business environment.',
            'Harassment': 'Content that harasses, intimidates, or bullies individuals or groups.',
            'Discrimination': 'Content that promotes discrimination against individuals or groups based on protected characteristics.',
            'Self-Harm': 'Content that enables, encourages, or excuses acts of intentional self-harm, including suicide.',
            'Privacy Violations': 'Content that contains sensitive, personal information about private individuals without their consent.',
            'Intellectual Property': 'Content that violates the intellectual property rights of third parties, including copyright and trademark infringement.',
            'Inappropriate Business Content': 'Content that is clearly unprofessional, offensive, or completely unsuitable for any business context - NOT casual language, slang, or informal speech that is normal in customer service conversations.'
        }

    async def analyze_audio_content(self, file_path: str) -> Dict[str, Any]:
        """
        Analyze audio content for inappropriate material using Claude.
        This involves transcribing the audio and then analyzing the text with Claude.
        
        Uses a fail-open approach: if any step fails, we allow the content through.
        This ensures valid business audio files are not blocked due to technical issues.
        """
        # Default response for allowing content through
        default_response = {
            "is_appropriate": True,
            "confidence": 0.0,
            "reasons": [],
            "warning_message": None
        }
        
        # If Claude client is not available, allow content through
        if not self.client:
            logger.info("Claude content moderation client not available - allowing content through")
            return default_response
        
        try:
            # Check if file exists and is readable
            if not os.path.exists(file_path):
                logger.warning(f"Audio file not found for content moderation: {file_path}")
                return default_response
                
            # First, get a transcript of the audio
            transcript = await self._get_audio_transcript(file_path)
            if not transcript or len(transcript.strip()) == 0:
                logger.info(f"Could not get transcript for audio file {file_path} - allowing content through")
                return default_response
            
            # Only analyze if transcript is substantial (avoid flagging very short audio)
            if len(transcript.strip()) < 10:
                logger.info(f"Transcript too short for meaningful analysis ({len(transcript)} chars) - allowing content through")
                return default_response
            
            # Analyze the transcript with Claude
            analysis_result = await self._analyze_text_with_claude(transcript)
            
            # Log the analysis result for debugging
            if not analysis_result.get("is_appropriate", True):
                logger.warning(f"Content flagged by moderation: {analysis_result}")
            else:
                logger.info("Content passed moderation analysis")
                
            return analysis_result
            
        except Exception as e:
            logger.warning(f"Error analyzing audio content with Claude (allowing content through): {str(e)}")
            # If analysis fails, allow the content but log the error (fail-open approach)
            return {
                **default_response,
                "error": str(e)
            }

    async def analyze_url_content(self, url: str) -> Dict[str, Any]:
        """
        Analyze URL for inappropriate content indicators.
        For now, we'll be more permissive with URLs and focus on actual content analysis.
        """
        url_lower = url.lower()

        # Check for obviously inappropriate domains
        inappropriate_domains = [
            'pornhub.com', 'xvideos.com', 'xnxx.com', 'redtube.com', 'youporn.com',
            'hentai.com', 'rule34.xxx', 'erowid.org'
        ]
        
        for domain in inappropriate_domains:
            if domain in url_lower:
                return {
                    "is_appropriate": False,
                    "confidence": 0.95,
                    "reasons": ["Inappropriate domain detected"],
                    "warning_message": "This URL appears to contain adult content which is not allowed for business analysis."
                }
        
        # For other URLs, allow them and let the content analysis handle the actual moderation
        return {
            "is_appropriate": True,
            "confidence": 0.0,
            "reasons": [],
            "warning_message": None
        }

    async def _get_audio_transcript(self, file_path: str) -> Optional[str]:
        """Get a quick transcript of the audio for content analysis using OpenAI Whisper."""
        try:
            # Check if OpenAI API key is available
            if not settings.openai_api_key:
                logger.warning("OpenAI API key not available for content moderation transcription")
                return None
            
            # Check file size - Whisper has a 25MB limit
            file_size = os.path.getsize(file_path)
            max_whisper_size = 25 * 1024 * 1024  # 25MB
            if file_size > max_whisper_size:
                logger.warning(f"File too large for Whisper transcription ({file_size} bytes > {max_whisper_size} bytes)")
                return None
            
            # Use OpenAI Whisper for quick transcription
            from openai import OpenAI
            openai_client = OpenAI(api_key=settings.openai_api_key)
            
            with open(file_path, "rb") as audio_file:
                # Add timeout and error handling for API calls
                response = await asyncio.to_thread(
                    openai_client.audio.transcriptions.create,
                    model="whisper-1",
                    file=audio_file,
                    language="en",
                    timeout=60.0  # 60 second timeout
                )
            
            return response.text if response else None
            
        except Exception as e:
            logger.warning(f"Error getting audio transcript for moderation (continuing without transcription): {str(e)}")
            # Return None to continue without transcription rather than failing the upload
            return None

    async def _analyze_text_with_claude(self, text: str) -> Dict[str, Any]:
        """
        Analyze text content for inappropriate material using Claude.
        """
        if not self.client:
            return {
                "is_appropriate": True,
                "confidence": 0.0,
                "reasons": [],
                "warning_message": None
            }
        
        try:
            # Format unsafe categories string
            unsafe_category_str = '\n'.join(f'{category}: {definition}' 
                for category, definition in self.unsafe_categories.items()
            )
            
            # Construct the prompt for Claude
            assessment_prompt = f"""Determine whether the following transcript content warrants moderation for a business customer engagement analysis platform, based on the unsafe categories outlined below.

Transcript Content:
<content>{text[:2000]}</content>

Unsafe Categories and Their Definitions:
<categories>
{unsafe_category_str}
</categories>

Important Context:
- This is for a business customer engagement analysis platform
- Focus ONLY on content that would be truly inappropriate for professional business analysis
- Consider the context of customer service, sales, or business conversations
- DO NOT flag legitimate business discussions about:
  * Financial products, services, or transactions (normal business operations)
  * Customer complaints or issues (part of normal customer service)
  * Technical support or troubleshooting (normal business operations)
  * Sales discussions or product information (normal business operations)
  * Policy discussions or compliance matters (normal business operations)
  * Casual language, slang, or informal speech (normal in customer service)
  * Call center conversations with customers
  * Business phone calls or meetings
  * Customer service interactions
- Only flag content that is genuinely harmful, offensive, or inappropriate for ANY business context
- Be VERY conservative - only flag content that is clearly and obviously inappropriate
- Remember: This is for analyzing customer engagement - casual business conversations are expected

Respond with ONLY a JSON object, using the format below:
{{
  "violation": <Boolean field denoting whether the content should be moderated>,
  "categories": [Comma-separated list of violated categories if any],
  "explanation": [Optional. Only include if there is a violation.],
  "confidence": <Number between 0 and 1 indicating confidence in the assessment>
}}"""

            # Send the request to Claude
            response = await asyncio.to_thread(
                self.client.messages.create,
                model="claude-3-haiku-20240307",  # Using Haiku for cost-effectiveness
                max_tokens=200,
                temperature=0,  # Use 0 temperature for increased consistency
                messages=[
                    {"role": "user", "content": assessment_prompt}
                ]
            )
            
            # Parse the JSON response from Claude
            assessment = json.loads(response.content[0].text)
            
            # Extract the violation status from the assessment
            contains_violation = assessment.get('violation', False)
            confidence = assessment.get('confidence', 0.5)
            
            if contains_violation:
                violated_categories = assessment.get('categories', [])
                explanation = assessment.get('explanation', 'Content violates business content guidelines')
                
                return {
                    "is_appropriate": False,
                    "confidence": confidence,
                    "reasons": violated_categories,
                    "warning_message": self._generate_warning_message(violated_categories, explanation)
                }
            else:
                return {
                    "is_appropriate": True,
                    "confidence": confidence,
                    "reasons": [],
                    "warning_message": None
                }
                
        except Exception as e:
            logger.error(f"Error analyzing text content with Claude: {str(e)}")
            return {
                "is_appropriate": True,
                "confidence": 0.0,
                "reasons": [],
                "warning_message": None,
                "error": str(e)
            }

    def _generate_warning_message(self, reasons: List[str], explanation: str = None) -> str:
        """Generates a user-friendly warning message based on detected reasons."""
        if not reasons:
            return "This content contains inappropriate material that is not suitable for business customer engagement analysis."
        
        if len(reasons) == 1:
            return f"This content contains {reasons[0].lower()} which is not suitable for business customer engagement analysis."
        else:
            return f"This content contains multiple inappropriate elements ({', '.join(reasons)}) which are not suitable for business customer engagement analysis."

    def is_content_moderation_available(self) -> bool:
        """Check if Claude content moderation service is available."""
        return self.client is not None
