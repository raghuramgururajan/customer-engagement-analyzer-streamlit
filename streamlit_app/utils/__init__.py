"""
Utility modules for Streamlit application.
"""

from streamlit_app.utils.api_client import api_client, APIClient
from streamlit_app.utils.session import (
    init_session_state,
    is_authenticated,
    get_auth_token,
    get_current_user,
    set_auth_token,
    set_current_user,
    clear_session,
    logout
)
from streamlit_app.utils.validators import (
    validate_email,
    validate_username,
    validate_password,
    validate_audio_file,
    validate_text_file,
    validate_url,
    format_file_size
)

__all__ = [
    "api_client",
    "APIClient",
    "init_session_state",
    "is_authenticated",
    "get_auth_token",
    "get_current_user",
    "set_auth_token",
    "set_current_user",
    "clear_session",
    "logout",
    "validate_email",
    "validate_username",
    "validate_password",
    "validate_audio_file",
    "validate_text_file",
    "validate_url",
    "format_file_size"
]
