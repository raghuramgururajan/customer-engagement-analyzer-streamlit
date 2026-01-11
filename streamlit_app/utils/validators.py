"""
Input validation utilities.
"""

import re
from typing import Tuple
from streamlit_app.config import (
    ALLOWED_AUDIO_FORMATS, 
    ALLOWED_TEXT_FORMATS,
    MAX_FILE_SIZE_MB,
    MAX_TEXT_FILE_SIZE_MB
)


def validate_email(email: str) -> Tuple[bool, str]:
    """
    Validate email format.
    
    Returns:
        Tuple of (is_valid, error_message)
    """
    if not email:
        return False, "Email is required"
    
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    if not re.match(pattern, email):
        return False, "Invalid email format"
    
    return True, ""


def validate_username(username: str) -> Tuple[bool, str]:
    """
    Validate username format.
    
    Returns:
        Tuple of (is_valid, error_message)
    """
    if not username:
        return False, "Username is required"
    
    if len(username) < 3:
        return False, "Username must be at least 3 characters"
    
    if len(username) > 50:
        return False, "Username must be less than 50 characters"
    
    if not re.match(r'^[a-zA-Z0-9_-]+$', username):
        return False, "Username can only contain letters, numbers, hyphens, and underscores"
    
    return True, ""


def validate_password(password: str) -> Tuple[bool, str]:
    """
    Validate password strength.
    
    Returns:
        Tuple of (is_valid, error_message)
    """
    if not password:
        return False, "Password is required"
    
    if len(password) < 8:
        return False, "Password must be at least 8 characters"
    
    if len(password) > 100:
        return False, "Password must be less than 100 characters"
    
    return True, ""


def validate_audio_file(filename: str, file_size: int) -> Tuple[bool, str]:
    """
    Validate audio file format and size.
    
    Args:
        filename: Name of the file
        file_size: Size of the file in bytes
    
    Returns:
        Tuple of (is_valid, error_message)
    """
    # Check file extension
    file_ext = "." + filename.split(".")[-1].lower()
    if file_ext not in ALLOWED_AUDIO_FORMATS:
        return False, f"Invalid file format. Allowed formats: {', '.join(ALLOWED_AUDIO_FORMATS)}"
    
    # Check file size
    max_size_bytes = MAX_FILE_SIZE_MB * 1024 * 1024
    if file_size > max_size_bytes:
        return False, f"File too large. Maximum size: {MAX_FILE_SIZE_MB}MB"
    
    return True, ""


def validate_text_file(filename: str, file_size: int) -> Tuple[bool, str]:
    """
    Validate text file format and size.
    
    Args:
        filename: Name of the file
        file_size: Size of the file in bytes
    
    Returns:
        Tuple of (is_valid, error_message)
    """
    # Check file extension
    file_ext = "." + filename.split(".")[-1].lower()
    if file_ext not in ALLOWED_TEXT_FORMATS:
        return False, f"Invalid file format. Allowed formats: {', '.join(ALLOWED_TEXT_FORMATS)}"
    
    # Check file size
    max_size_bytes = MAX_TEXT_FILE_SIZE_MB * 1024 * 1024
    if file_size > max_size_bytes:
        return False, f"File too large. Maximum size: {MAX_TEXT_FILE_SIZE_MB}MB"
    
    return True, ""


def validate_url(url: str) -> Tuple[bool, str]:
    """
    Validate URL format.
    
    Returns:
        Tuple of (is_valid, error_message)
    """
    if not url:
        return False, "URL is required"
    
    pattern = r'^https?://[^\s/$.?#].[^\s]*$'
    if not re.match(pattern, url):
        return False, "Invalid URL format"
    
    return True, ""


def format_file_size(size_bytes: int) -> str:
    """
    Format file size in human-readable format.
    
    Args:
        size_bytes: Size in bytes
    
    Returns:
        Formatted string (e.g., "1.5 MB")
    """
    if size_bytes < 1024:
        return f"{size_bytes} B"
    elif size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    elif size_bytes < 1024 * 1024 * 1024:
        return f"{size_bytes / (1024 * 1024):.1f} MB"
    else:
        return f"{size_bytes / (1024 * 1024 * 1024):.1f} GB"
