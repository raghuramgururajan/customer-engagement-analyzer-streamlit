"""
Service for downloading audio/video files from URLs.
"""

import os
import uuid
import asyncio
import aiohttp
import aiofiles
import subprocess
import tempfile
from typing import Optional, Tuple
from urllib.parse import urlparse
from loguru import logger

from backend.core.config import settings


class URLDownloadService:
    """Service for downloading audio/video files from URLs."""
    
    def __init__(self):
        self.supported_extensions = {
            '.mp3', '.wav', '.m4a', '.flac', '.ogg', '.aac',
            '.mp4', '.avi', '.mov', '.mkv', '.webm', '.m4v'
        }
        self.max_file_size = 500 * 1024 * 1024  # 500MB limit
        self.timeout = 300  # 5 minutes timeout
        
        # Video platform domains (excluding YouTube which is blocked)
        self.video_platforms = {
            'vimeo.com', 'dailymotion.com', 'twitch.tv',
            'facebook.com', 'instagram.com', 'tiktok.com'
        }
    
    def _is_video_platform_url(self, url: str) -> bool:
        """Check if URL is from a video platform."""
        parsed_url = urlparse(url)
        domain = parsed_url.netloc.lower()
        
        # Remove www. prefix
        if domain.startswith('www.'):
            domain = domain[4:]
        
        return any(platform in domain for platform in self.video_platforms)
    
    def _is_youtube_url(self, url: str) -> bool:
        """Check if URL is specifically from YouTube."""
        parsed_url = urlparse(url)
        domain = parsed_url.netloc.lower()
        
        # Remove www. prefix
        if domain.startswith('www.'):
            domain = domain[4:]
        
        youtube_domains = {'youtube.com', 'youtu.be', 'm.youtube.com'}
        return any(youtube_domain in domain for youtube_domain in youtube_domains)
    
    async def _extract_audio_from_video_platform(self, url: str, custom_filename: Optional[str] = None) -> Tuple[str, str, int]:
        """
        Extract audio from video platform URLs using yt-dlp.
        
        Args:
            url: Video platform URL
            custom_filename: Optional custom filename
            
        Returns:
            Tuple of (file_path, filename, file_size)
        """
        try:
            logger.info(f"Extracting audio from video platform: {url}")
            
            # Generate filename
            if custom_filename:
                filename = custom_filename
                if not any(filename.lower().endswith(ext) for ext in ['.mp3', '.wav', '.m4a']):
                    filename += '.mp3'
            else:
                filename = f"extracted_audio_{uuid.uuid4().hex[:8]}.mp3"
            
            # Create file path
            file_path = os.path.join(settings.upload_dir, filename)
            
            # Try multiple extraction strategies
            extraction_strategies = [
                # Strategy 1: Best quality with YouTube-specific options
                [
                    'yt-dlp',
                    '--extract-audio',
                    '--audio-format', 'mp3',
                    '--audio-quality', '192K',
                    '--output', file_path.replace('.mp3', '.%(ext)s'),
                    '--max-filesize', f'{self.max_file_size // (1024*1024)}M',
                    '--no-warnings',
                    '--ignore-errors',
                    '--user-agent', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
                    '--referer', 'https://www.youtube.com/',
                    '--sleep-interval', '1',
                    '--max-sleep-interval', '3',
                    url
                ],
                # Strategy 2: More permissive format selection with anti-bot measures
                [
                    'yt-dlp',
                    '--extract-audio',
                    '--audio-format', 'best',
                    '--output', file_path.replace('.mp3', '.%(ext)s'),
                    '--max-filesize', f'{self.max_file_size // (1024*1024)}M',
                    '--no-warnings',
                    '--ignore-errors',
                    '--format', 'bestaudio[ext=m4a]/bestaudio[ext=webm]/bestaudio',
                    '--user-agent', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
                    '--referer', 'https://www.youtube.com/',
                    '--sleep-interval', '2',
                    '--max-sleep-interval', '5',
                    url
                ],
                # Strategy 3: Direct download with conversion and enhanced anti-bot measures
                [
                    'yt-dlp',
                    '--format', 'bestaudio[ext=m4a]/bestaudio[ext=webm]/bestaudio',
                    '--output', file_path.replace('.mp3', '.%(ext)s'),
                    '--max-filesize', f'{self.max_file_size // (1024*1024)}M',
                    '--no-warnings',
                    '--ignore-errors',
                    '--user-agent', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
                    '--referer', 'https://www.youtube.com/',
                    '--sleep-interval', '3',
                    '--max-sleep-interval', '7',
                    '--extractor-args', 'youtube:player_client=android,web',
                    url
                ],
                # Strategy 4: Fallback with minimal options
                [
                    'yt-dlp',
                    '--extract-audio',
                    '--audio-format', 'mp3',
                    '--output', file_path.replace('.mp3', '.%(ext)s'),
                    '--max-filesize', f'{self.max_file_size // (1024*1024)}M',
                    '--no-warnings',
                    '--ignore-errors',
                    '--user-agent', 'Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)',
                    url
                ]
            ]
            
            last_error = None
            for i, cmd in enumerate(extraction_strategies):
                try:
                    logger.info(f"Trying extraction strategy {i+1}: {' '.join(cmd[1:4])}")
                    
                    # Run yt-dlp command
                    process = await asyncio.create_subprocess_exec(
                        *cmd,
                        stdout=asyncio.subprocess.PIPE,
                        stderr=asyncio.subprocess.PIPE
                    )
                    
                    stdout, stderr = await process.communicate()
                    
                    if process.returncode == 0:
                        # Check if file was created
                        if os.path.exists(file_path):
                            break
                        
                        # yt-dlp might have created a different filename
                        base_path = file_path.replace('.mp3', '')
                        for ext in ['.mp3', '.m4a', '.webm', '.ogg', '.wav']:
                            potential_path = base_path + ext
                            if os.path.exists(potential_path):
                                file_path = potential_path
                                filename = os.path.basename(potential_path)
                                break
                        else:
                            # Try to find any audio file in the directory
                            import glob
                            pattern = os.path.join(settings.upload_dir, f"*{uuid.uuid4().hex[:8]}*")
                            matching_files = glob.glob(pattern)
                            if matching_files:
                                file_path = matching_files[0]
                                filename = os.path.basename(file_path)
                            else:
                                continue
                        break
                    else:
                        error_msg = stderr.decode() if stderr else "Unknown error"
                        last_error = error_msg
                        logger.warning(f"Strategy {i+1} failed: {error_msg}")
                        continue
                        
                except Exception as e:
                    last_error = str(e)
                    logger.warning(f"Strategy {i+1} exception: {str(e)}")
                    continue
            
            # Check if any strategy succeeded
            if not os.path.exists(file_path):
                error_msg = last_error or "All extraction strategies failed"
                logger.error(f"All yt-dlp strategies failed. Last error: {error_msg}")
                raise ValueError(f"Failed to extract audio: {error_msg}")
            
            file_size = os.path.getsize(file_path)
            
            if file_size > self.max_file_size:
                os.remove(file_path)
                raise ValueError(f"Extracted file too large: {file_size} bytes (max: {self.max_file_size})")
            
            logger.info(f"Audio extraction completed: {filename} ({file_size} bytes)")
            return file_path, filename, file_size
            
        except Exception as e:
            logger.error(f"Error extracting audio from video platform: {str(e)}")
            raise

    async def download_from_url(self, url: str, custom_filename: Optional[str] = None) -> Tuple[str, str, int]:
        """
        Download audio/video file from URL.
        
        Args:
            url: URL to the audio/video file
            custom_filename: Optional custom filename
            
        Returns:
            Tuple of (file_path, filename, file_size)
        """
        try:
            logger.info(f"Starting download from URL: {url}")
            
            # Validate URL
            parsed_url = urlparse(url)
            if not parsed_url.scheme or not parsed_url.netloc:
                raise ValueError("Invalid URL format")
            
            # Check if it's a YouTube URL and reject it
            if self._is_youtube_url(url):
                raise ValueError("YouTube URLs are not supported. YouTube does not allow parsing audio transcripts from their platform due to their terms of service and content protection policies. Please use direct audio file URLs or other supported platforms.")
            
            # Check if it's a video platform URL
            if self._is_video_platform_url(url):
                return await self._extract_audio_from_video_platform(url, custom_filename)
            
            # Handle direct file URLs
            # Generate filename
            if custom_filename:
                filename = custom_filename
            else:
                # Extract filename from URL
                filename = os.path.basename(parsed_url.path)
                if not filename or '.' not in filename:
                    # Generate filename with extension based on content type
                    filename = f"downloaded_audio_{uuid.uuid4().hex[:8]}.mp3"
            
            # Ensure filename has valid extension
            if not any(filename.lower().endswith(ext) for ext in self.supported_extensions):
                filename += '.mp3'  # Default to mp3
            
            # Create file path
            file_path = os.path.join(settings.upload_dir, filename)
            
            # Download file
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=self.timeout)) as session:
                async with session.get(url) as response:
                    if response.status != 200:
                        raise ValueError(f"Failed to download file: HTTP {response.status}")
                    
                    # Check content type
                    content_type = response.headers.get('content-type', '').lower()
                    if not self._is_valid_content_type(content_type):
                        logger.warning(f"Unexpected content type: {content_type}")
                    
                    # Check file size
                    content_length = response.headers.get('content-length')
                    if content_length and int(content_length) > self.max_file_size:
                        raise ValueError(f"File too large: {content_length} bytes (max: {self.max_file_size})")
                    
                    # Download and save file
                    file_size = 0
                    async with aiofiles.open(file_path, 'wb') as f:
                        async for chunk in response.content.iter_chunked(8192):
                            file_size += len(chunk)
                            if file_size > self.max_file_size:
                                # Clean up partial file
                                await f.close()
                                if os.path.exists(file_path):
                                    os.remove(file_path)
                                raise ValueError(f"File too large: {file_size} bytes (max: {self.max_file_size})")
                            await f.write(chunk)
            
            logger.info(f"Download completed: {filename} ({file_size} bytes)")
            return file_path, filename, file_size
            
        except Exception as e:
            logger.error(f"Error downloading from URL: {str(e)}")
            raise
    
    def _is_valid_content_type(self, content_type: str) -> bool:
        """Check if content type is valid for audio/video."""
        valid_types = [
            'audio/', 'video/',
            'application/octet-stream',  # Some servers don't set proper content type
            'application/mp4',
            'application/x-mpegURL'
        ]
        return any(content_type.startswith(valid_type) for valid_type in valid_types)
    
    def validate_url(self, url: str) -> bool:
        """Validate if URL is properly formatted."""
        try:
            parsed_url = urlparse(url)
            return bool(parsed_url.scheme and parsed_url.netloc)
        except Exception:
            return False
    
    async def get_file_info(self, url: str) -> dict:
        """
        Get file information from URL without downloading.
        
        Args:
            url: URL to check
            
        Returns:
            Dictionary with file information
        """
        try:
            # Check if it's a YouTube URL and reject it
            if self._is_youtube_url(url):
                return {
                    'size': None,
                    'content_type': None,
                    'accessible': False,
                    'platform': 'youtube',
                    'error': 'YouTube URLs are not supported. YouTube does not allow parsing audio transcripts from their platform due to their terms of service and content protection policies. Please use direct audio file URLs or other supported platforms.'
                }
            
            # Check if it's a video platform URL
            if self._is_video_platform_url(url):
                return await self._get_video_platform_info(url)
            
            # Handle direct file URLs
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30)) as session:
                async with session.head(url) as response:
                    if response.status != 200:
                        raise ValueError(f"Failed to access URL: HTTP {response.status}")
                    
                    content_length = response.headers.get('content-length')
                    content_type = response.headers.get('content-type', '')
                    
                    return {
                        'size': int(content_length) if content_length else None,
                        'content_type': content_type,
                        'accessible': True,
                        'platform': 'direct'
                    }
        except Exception as e:
            logger.error(f"Error getting file info: {str(e)}")
            return {
                'size': None,
                'content_type': None,
                'accessible': False,
                'error': str(e),
                'platform': 'unknown'
            }
    
    async def _get_video_platform_info(self, url: str) -> dict:
        """
        Get information about video platform URLs using yt-dlp.
        
        Args:
            url: Video platform URL
            
        Returns:
            Dictionary with video information
        """
        try:
            # Try multiple strategies to get video info
            info_strategies = [
                # Strategy 1: Standard info extraction with anti-bot measures
                [
                    'yt-dlp',
                    '--dump-json',
                    '--no-download',
                    '--no-warnings',
                    '--ignore-errors',
                    '--user-agent', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
                    '--referer', 'https://www.youtube.com/',
                    url
                ],
                # Strategy 2: More permissive extraction with enhanced options
                [
                    'yt-dlp',
                    '--dump-json',
                    '--no-download',
                    '--no-warnings',
                    '--ignore-errors',
                    '--format', 'bestaudio[ext=m4a]/bestaudio[ext=webm]/bestaudio',
                    '--user-agent', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
                    '--referer', 'https://www.youtube.com/',
                    '--extractor-args', 'youtube:player_client=android,web',
                    url
                ],
                # Strategy 3: Fallback with minimal options
                [
                    'yt-dlp',
                    '--dump-json',
                    '--no-download',
                    '--no-warnings',
                    '--ignore-errors',
                    '--user-agent', 'Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)',
                    url
                ]
            ]
            
            last_error = None
            for i, cmd in enumerate(info_strategies):
                try:
                    logger.info(f"Trying info strategy {i+1}")
                    
                    process = await asyncio.create_subprocess_exec(
                        *cmd,
                        stdout=asyncio.subprocess.PIPE,
                        stderr=asyncio.subprocess.PIPE
                    )
                    
                    stdout, stderr = await process.communicate()
                    
                    if process.returncode == 0 and stdout:
                        # Parse yt-dlp output
                        import json
                        try:
                            video_info = json.loads(stdout.decode())
                            
                            # Extract relevant information
                            duration = video_info.get('duration', 0)
                            title = video_info.get('title', 'Unknown')
                            uploader = video_info.get('uploader', 'Unknown')
                            
                            # Estimate file size (rough approximation)
                            estimated_size = duration * 100000  # ~100KB per second for audio
                            
                            return {
                                'size': estimated_size,
                                'content_type': 'video',
                                'accessible': True,
                                'platform': 'video_platform',
                                'title': title,
                                'uploader': uploader,
                                'duration': duration,
                                'estimated_size': estimated_size
                            }
                        except json.JSONDecodeError:
                            logger.warning(f"Strategy {i+1} returned invalid JSON")
                            continue
                    else:
                        error_msg = stderr.decode() if stderr else "Unknown error"
                        last_error = error_msg
                        logger.warning(f"Info strategy {i+1} failed: {error_msg}")
                        continue
                        
                except Exception as e:
                    last_error = str(e)
                    logger.warning(f"Info strategy {i+1} exception: {str(e)}")
                    continue
            
            # If all strategies failed, return a generic response
            logger.warning(f"All info strategies failed. Last error: {last_error}")
            return {
                'size': None,
                'content_type': 'video',
                'accessible': True,  # Assume accessible for extraction attempt
                'platform': 'video_platform',
                'title': 'Unknown',
                'uploader': 'Unknown',
                'duration': 0,
                'estimated_size': None,
                'warning': 'Could not get detailed video info, but extraction may still work'
            }
            
        except Exception as e:
            logger.error(f"Error getting video platform info: {str(e)}")
            return {
                'size': None,
                'content_type': 'video',
                'accessible': True,  # Assume accessible for extraction attempt
                'error': str(e),
                'platform': 'video_platform'
            }
